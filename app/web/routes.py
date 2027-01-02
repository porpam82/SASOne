"""Authenticated installation, source, review and immutable report workflows."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import shutil
from zipfile import ZIP_DEFLATED, ZipFile
from urllib.parse import quote
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, Response, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile
from starlette.concurrency import run_in_threadpool
from .. import db, config
from .. import auth
from ..preferences import load as load_preferences, save as save_preferences
from ..platform_service import PLATFORMS, TOPOLOGIES, contained, field_groups, fields_and_records, installation_summary
from ..platforms.viya4.collector import resolve
from ..platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers
from .security import form_data

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent/'templates')
from .i18n import translate as _translate
templates.env.globals['t'] = lambda key: _translate(key, 'en')
BUSY = {'receiving','editing','queued','regenerate','extracting','generating'}
NEW_VIYA_REQUIRED_KEYS = (
    'customer.name', 'document.solution_name', 'deployment.environment', 'engagement.start_date', 'engagement.end_date',
    'cluster.tenancy', 'cluster.infrastructure_as_code', 'cluster.infrastructure_as_code_owner',
    'cluster.availability_zone_scope',
    'deployment.application_exposure', 'deployment.sas_util',
    'deployment.kubernetes_deployment_account', 'deployment.server',
)
NEW_VIYA_OPTIONAL_KEYS = (
    'document.author', 'document.distribution', 'engagement.customer_personnel',
    'engagement.sas_personnel', 'engagement.issues_encountered', 'engagement.resolved_issues',
    'engagement.outstanding_issues', 'engagement.support_cases', 'deployment.custom_configurations',
)

SAS94_PORTAL_KEYS = ('customer.name', 'deployment.environment', 'document.author',
                     'engagement.dates',
                     'engagement.customer_contacts', 'engagement.sas_contacts',
                     'document.distribution')
ENVIRONMENT_CHOICES = ('Production', 'Pre-Production', 'UAT / Quality', 'Test',
                       'Development', 'Sandbox')

def _other_answer(form, key):
    value = str(form.get(key, '') or '').strip()
    if value == '__other__':
        value = str(form.get(key + '__custom', '') or '').strip()
    return value

def _tabular_answers(form):
    """Convert repeated portal table controls to the existing line format."""
    from ..platforms.viya4.fields import TABLE_SCHEMAS
    result = {}
    for key, schema in TABLE_SCHEMAS.items():
        columns = schema['columns']
        values = [form.getlist(key + '__' + str(index)) for index in range(len(columns))]
        count = max((len(items) for items in values), default=0)
        rows = []
        for index in range(count):
            row = [items[index].strip() if index < len(items) else '' for items in values]
            if schema.get('kind') == 'personnel' and len(row) > 1 and row[1] == '__other__':
                custom = form.getlist(key + '__1__custom')
                row[1] = custom[index].strip() if index < len(custom) else ''
            if any(row):
                rows.append(' | '.join(row))
        if rows:
            result[key] = '\n'.join(rows)
    return result


def _sas94_tabular_answers(form):
    """Read SAS 9.4's native repeatable tables without changing Viya keys."""
    result = _tabular_answers(form)
    values = [form.getlist('document.distribution__' + str(index)) for index in range(3)]
    count = max((len(items) for items in values), default=0)
    rows = []
    for index in range(count):
        row = [items[index].strip() if index < len(items) else '' for items in values]
        if any(row):
            rows.append(' | '.join(row))
    if rows:
        result['document.distribution'] = '\n'.join(rows)
    return result


def render(request, name, **values):
    from .i18n import translate, language
    lang = language(getattr(request.state, 'lang', 'en'))
    context = {'csrf': getattr(request.state, 'csrf', ''), 'user': getattr(request.state, 'user', None),
        'is_admin': auth.is_admin(getattr(request.state, 'user', None)),
        'platforms': PLATFORMS, 'topologies': TOPOLOGIES, 'active_page': request.url.path, 'lang': lang,
        't': lambda key: translate(key, lang)}
    context.update(values)
    return templates.TemplateResponse(request=request, name=name, context=context)


async def http_error(request, exc):
    if request.url.path.endswith('/status') or request.url.path == '/health' or 'application/json' in request.headers.get('accept',''):
        return JSONResponse({'detail': exc.detail}, status_code=exc.status_code)
    message = exc.detail
    response = render(request, 'error.html', message=message, status=exc.status_code)
    response.status_code = exc.status_code
    return response


def own_job(request, ident, *, include_extracted=True):
    job = db.get_for_user(ident, request.state.user['id'], include_extracted=include_extracted)
    if not job:
        raise HTTPException(404, 'This installation is not available for your account.')
    return job


def filename(value):
    return Path(str(value).replace('\\','/')).name[:180] or 'file'


def _revision(form):
    try:
        value = int(form['revision'])
        if value < 0:
            raise ValueError
        return value
    except (KeyError, ValueError, TypeError):
        raise HTTPException(428, 'The page revision is required. Refresh before saving.')


def _admit(incoming=0):
    with db.connect() as conn:
        count = conn.execute("SELECT count(*) FROM installations WHERE state IN ('receiving','queued','regenerate','extracting','generating') AND lifecycle='active'").fetchone()[0]
    if count >= int(os.environ.get('MAX_QUEUED_JOBS', '20')):
        raise HTTPException(429, 'The queue is busy. Wait before uploading more collections.')
    minimum = int(os.environ.get('MIN_FREE_SPACE_MB', '256')) * 1024**2
    reservation = incoming + (count + 1) * config.MAX_JOB_DISK_BYTES
    if shutil.disk_usage(config.DATA_DIR).free < minimum + reservation:
        raise HTTPException(507, 'Storage needs attention before accepting more files.')
    used = 0
    for path in config.DATA_DIR.rglob('*'):
        try:
            if path.is_file() and not path.is_symlink():
                used += path.stat().st_size
        except FileNotFoundError:
            continue  # Retention may remove an already claimed expired file.
    if used + reservation > config.MAX_STORAGE_BYTES:
        raise HTTPException(507, 'The storage limit has been reached. Review retention or capacity.')


async def save_upload(upload, path, limit):
    size = 0
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        with path.open('xb') as out:
            while chunk := await upload.read(1024*1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, 'The file exceeds the permitted size.')
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        path.chmod(0o600)
    except Exception:
        # This is only the uncommitted file created by this request.
        path.unlink(missing_ok=True)
        raise
    return size


async def optional_logo(form, folder, attachments):
    item = form.get('customer_logo')
    if isinstance(item, UploadFile) and item.filename:
        raw = await item.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise HTTPException(413, 'The logo can be at most 4 MB.')
        try:
            from PIL import Image
            from io import BytesIO
            image = Image.open(BytesIO(raw))
            image.verify()
            image = Image.open(BytesIO(raw)).convert('RGBA')
            out = BytesIO()
            image.save(out, format='PNG', optimize=True)
            raw = out.getvalue()
        except Exception as exc:
            raise HTTPException(400, 'The logo must be a valid image.') from exc
        stored = 'logo-' + secrets.token_hex(16) + '.png'
        path = folder / stored
        path.write_bytes(raw)
        path.chmod(0o600)
        attachments['customer_logo'] = {'name': filename(item.filename), 'stored': stored,
            'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'uploaded_at': db.now()}


async def supplementary(form, folder, answers, attachments):
    excel = form.get('excel')
    if isinstance(excel, UploadFile) and excel.filename:
        data = await excel.read(5*1024*1024+1)
        if len(data) > 5*1024*1024:
            raise HTTPException(413, 'The Excel file can be at most 5 MB.')
        try:
            imported = await run_in_threadpool(import_workbook, data)
        except Exception as exc:
            raise HTTPException(400, 'The compatibility workbook could not be validated.') from exc
        answers = merge_answers(answers, imported)
        stored = 'complement-' + secrets.token_hex(8) + '.xlsx'
        (folder/stored).write_bytes(data)
        (folder/stored).chmod(0o600)
        attachments['excel'] = {'stored': stored, 'name': filename(excel.filename),
            'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data), 'uploaded_at': db.now()}
    deployments = [item for item in form.getlist('deployment') if isinstance(item, UploadFile) and item.filename]
    kinds = set()
    for item in deployments:
        ext = Path(filename(item.filename)).suffix.lower()
        if ext not in {'.txt','.log','.md','.html','.htm','.pdf','.docx','.json'}:
            raise HTTPException(400, 'This supplement format is not supported.')
        kind = 'deployment_data' if ext == '.json' else 'deployment'
        if kind in kinds:
            raise HTTPException(400, 'Upload only one report and one ARK data file per revision.')
        kinds.add(kind)
    for item in deployments:
        ext = Path(filename(item.filename)).suffix.lower()
        kind = 'deployment_data' if ext == '.json' else 'deployment'
        stored = kind + '-' + secrets.token_hex(8) + ext
        size = await save_upload(item, folder/stored, (25 if kind == 'deployment_data' else 20)*1024*1024)
        from ..platform_service import digest
        attachments[kind] = {'stored': stored, 'name': filename(item.filename), 'size': size,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now()}
    from ..platforms.viya4.web_sources import UPLOAD_LIMITS
    allowed = {'project_zip': {'.zip'}, 'license': {'.jwt','.txt'}, 'procsetinit': {'.txt','.log'}}
    for kind, extensions in allowed.items():
        item = form.get(kind)
        if not isinstance(item, UploadFile) or not item.filename:
            continue
        ext = Path(filename(item.filename)).suffix.lower()
        if ext not in extensions:
            raise HTTPException(400, 'This Viya supplement format is not supported.')
        stored = kind + '-' + secrets.token_hex(8) + ext
        size = await save_upload(item, folder/stored, UPLOAD_LIMITS[kind])
        from ..platform_service import digest
        attachments[kind] = {'stored': stored, 'name': filename(item.filename), 'size': size,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now()}
    replacement_project = form.get('project_zip')
    if ('selected_project' in form and attachments.get('project_zip')
            and not (isinstance(replacement_project,UploadFile) and replacement_project.filename)):
        # The worker validates this stable ID against the exact immutable ZIP
        # and primary collection before any candidate facts can be used.
        attachments['project_zip']['selected_project'] = str(form['selected_project'])[:100] or None
    return answers, attachments


async def collection_uploads(form, folder, platform, existing=()):
    uploads = [item for key in ('archive','collections') for item in form.getlist(key)
               if isinstance(item, UploadFile) and item.filename]
    result = deepcopy(list(existing))
    excluded = set(form.getlist('exclude_collection'))
    active_ids = {row.get('id') for row in result if row.get('active', True)}
    if excluded - active_ids or (excluded and excluded == active_ids and not uploads):
        raise HTTPException(400, 'Keep at least one collection or upload a replacement.')
    for row in result:
        if row.get('id') in excluded:
            row['active'] = False
    if uploads and (platform == 'viya4' or form.get('replace_sources') == '1'):
        for row in result:
            row['active'] = False
    total = 0
    from ..platform_service import digest
    for upload in uploads:
        name = filename(upload.filename)
        low = name.lower()
        valid = low.endswith(('.tgz','.tar.gz','.zip')) or (platform == 'sas94' and low.endswith(('.tar','.7z','.json','.zip')))
        if not valid:
            raise HTTPException(400, 'Viya accepts TGZ/TAR.GZ, ZIP, or project collections. SAS 9.4 accepts supported TAR, TGZ, ZIP, 7Z, or JSON evidence.')
        ext = '.tar.gz' if low.endswith('.tar.gz') else Path(low).suffix
        ident = secrets.token_hex(16)
        stored = 'collection-' + ident + ext
        size = await save_upload(upload, folder/stored, config.MAX_UPLOAD_BYTES-total)
        total += size
        result.append({'id': ident, 'stored': stored, 'name': name, 'size': size, 'active': True,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now(), 'platform': platform})
    return result, bool(uploads or excluded)


def _promote_project_zip(collections, folder, attachments):
    """Move a project.zip selected in the recollection picker to its supplement slot.

    Users commonly select both real Viya collection ZIPs and project.zip in one
    file dialog. The project is supplemental evidence and must never be handed
    to the collection extractor as if it were an ARK/TGZ collection.
    """
    for row in list(collections):
        stem = Path(row.get('name', '')).stem.casefold()
        if stem != 'project':
            continue
        collections.remove(row)
        attachments['project_zip'] = {
            'stored': row['stored'], 'name': row['name'], 'size': row['size'],
            'sha256': row['sha256'], 'uploaded_at': row['uploaded_at'],
        }
        break
    return collections, attachments


def _catalog(request):
    try:
        page = max(1, int(request.query_params.get('page', '1')))
    except ValueError:
        page = 1
    search = request.query_params.get('q','')[:160]
    platform = request.query_params.get('platform')
    if platform not in PLATFORMS:
        platform = None
    rows = db.list_for_user(request.state.user['id'], limit=26, offset=(page-1)*25, search=search, platform=platform)
    return dict(installations=rows[:25], page=page, has_next=len(rows)>25, query=search,
                selected_platform=platform or '', max_upload=config.MAX_UPLOAD_BYTES//1024//1024)


@router.get('/', response_class=HTMLResponse)
def index(request: Request):
    return render(request, 'index.html', **_catalog(request))


@router.get('/installations', response_class=HTMLResponse)
def installation_catalog(request: Request):
    return render(request, 'index.html', **_catalog(request))


@router.get('/installations/new', response_class=HTMLResponse)
def new_installation(request: Request):
    from dataclasses import asdict
    from ..platforms.viya4.fields import BY_KEY, CHOICES, ENGLISH, ROLE_CHOICES, TABLE_SCHEMAS
    viya_questions = []
    for key in (*NEW_VIYA_REQUIRED_KEYS, *NEW_VIYA_OPTIONAL_KEYS):
        field = BY_KEY[key]
        item = asdict(field)
        if getattr(request.state, 'lang', 'en') == 'en':
            item['label'] = ENGLISH.get(key, (field.label, ''))[0]
            item['hint'] = ENGLISH.get(key, (field.label, field.hint or ''))[1] or field.hint or ''
        else:
            item['label'] = field.label
            item['hint'] = field.hint or ''
        item['choices'] = list(CHOICES.get(key, ()))
        if key == 'deployment.environment':
            item['choices'] = list(ENVIRONMENT_CHOICES) + ['__other__']
            item['input_type'] = 'select'
        if key in TABLE_SCHEMAS:
            item['hint'] = ''
            item['table_schema'] = TABLE_SCHEMAS[key]
            item['role_choices'] = list(ROLE_CHOICES) if TABLE_SCHEMAS[key]['kind'] == 'personnel' else []
        if item['choices'] and item.get('input_type', 'text') == 'text':
            item['input_type'] = 'select'
        if key == 'software.products':
            item['input_type'] = 'multiselect'
        item['required'] = key in NEW_VIYA_REQUIRED_KEYS
        if key == 'cluster.availability_zone_scope': item['input_type'] = 'number'
        if key in {'engagement.start_date', 'engagement.end_date'}: item['input_type'] = 'date'
        if key.startswith('urls.'): item['input_type'] = 'url'
        if key == 'cluster.availability_zone_scope': item['value'] = '0'
        viya_questions.append(item)
    profile = load_preferences(request.state.user['id']).get('team_profile') or {}
    return render(request, 'new.html', max_upload=config.MAX_UPLOAD_BYTES//1024//1024,
                  viya_questions=viya_questions, environment_choices=ENVIRONMENT_CHOICES,
                  sas94_portal_keys=SAS94_PORTAL_KEYS, team_profile=profile)


@router.get('/reports', response_class=HTMLResponse)
def reports(request: Request):
    try:
        page = max(1, int(request.query_params.get('page', '1')))
    except ValueError:
        page = 1
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute('''SELECT v.installation_id,v.number,v.created_at,v.unresolved,
            v.confidentiality_policy,i.name,i.platform FROM versions v JOIN installations i ON i.id=v.installation_id
            WHERE i.owner_id=? AND i.lifecycle='active' ORDER BY v.created_at DESC LIMIT 26 OFFSET ?''',
            (request.state.user['id'], (page-1)*25))]
    return render(request, 'reports.html', reports=rows[:25], page=page, has_next=len(rows)>25)


@router.get('/collectors', response_class=HTMLResponse)
def collectors(request: Request):
    from ..collector_download import VIYA_VERSION, package
    name, _, checksum = package()
    version = name.removeprefix('SAS94_Collector_v').removesuffix('.tar.gz')
    return render(request, 'collectors.html', collector_version=version, collector_name=name,
                  collector_checksum=checksum, viya_version=VIYA_VERSION)


def _collector_package(platform):
    from ..collector_download import package, viya_package
    if platform == 'sas94':
        return package()
    if platform == 'viya4':
        return viya_package()
    raise HTTPException(404, 'Collector not found.')


@router.get('/collectors/{platform}/download')
def collector_download(request: Request, platform: str):
    name, content, checksum = _collector_package(platform)
    return Response(content, media_type='application/gzip',
        headers={'Content-Disposition': f'attachment; filename="{name}"', 'X-Content-SHA256': checksum})


@router.get('/collectors/{platform}/checksum')
def collector_checksum(request: Request, platform: str):
    name, _, checksum = _collector_package(platform)
    return Response(checksum + '  ' + name + '\n', media_type='text/plain',
        headers={'Content-Disposition': f'attachment; filename="{name}.sha256"'})


@router.get('/help', response_class=HTMLResponse)
def help_page(request: Request):
    return render(request, 'help.html')


@router.get('/business-case', response_class=HTMLResponse)
def business_case(request: Request):
    if not auth.is_admin(request.state.user):
        raise HTTPException(403, 'Administrator access is required.')
    with db.connect() as conn:
        kpi = dict(conn.execute("SELECT count(*) AS installations, coalesce(sum(CASE WHEN state='ready' THEN 1 ELSE 0 END),0) AS completed FROM installations").fetchone())
        kpi['sas94'] = conn.execute("SELECT count(*) FROM installations WHERE platform='sas94'").fetchone()[0]
        kpi['viya4'] = conn.execute("SELECT count(*) FROM installations WHERE platform='viya4'").fetchone()[0]
        kpi['hours'] = kpi['completed'] * 18
        network = {}
        for row in conn.execute("SELECT details FROM audit_events WHERE event='session.login'"):
            try:
                details = json.loads(row['details'] or '{}')
            except (TypeError, ValueError):
                details = {}
            code = details.get('country') if isinstance(details, dict) else None
            code = code if isinstance(code, str) and len(code) == 2 and code.isalpha() else 'UNKNOWN'
            code = code.upper()
            network[code] = network.get(code, 0) + 1
    team = {}
    pref_dir = config.DATA_DIR / 'preferences'
    if pref_dir.exists():
        for path in pref_dir.glob('*.json'):
            try:
                pref = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            code = pref.get('home_country') if isinstance(pref, dict) else None
            if isinstance(code, str) and len(code) == 2 and code.isalpha():
                code = code.upper(); team[code] = team.get(code, 0) + 1
    return render(request, 'business_case.html', kpi=kpi, network_countries=network,
                  team_countries=team)


@router.get('/settings', response_class=HTMLResponse)
def settings(request: Request):
    users = auth.list_users() if auth.is_admin(request.state.user) else []
    user_preferences = {account['id']: load_preferences(account['id']) for account in users}
    active_admin_count = sum(1 for account in users if account['role'] == 'admin' and account['is_active'])
    with db.connect() as conn:
        if auth.is_admin(request.state.user):
            query = '''SELECT a.created_at,a.event,a.installation_id,u.username AS actor_username
                       FROM audit_events a LEFT JOIN users u ON u.id=a.actor
                       ORDER BY a.id DESC LIMIT 30'''
            events = [dict(row) for row in conn.execute(query)]
        else:
            query = '''SELECT a.created_at,a.event,a.installation_id,u.username AS actor_username
                       FROM audit_events a LEFT JOIN users u ON u.id=a.actor
                       WHERE a.actor=? ORDER BY a.id DESC LIMIT 30'''
            events = [dict(row) for row in conn.execute(query, (request.state.user['id'],))]
    return render(request, 'settings.html', audit_events=events, users=users, user_preferences=user_preferences, active_admin_count=active_admin_count, preferences=load_preferences(request.state.user['id']))


def _settings_response(request, *, notice=None, error=None, status=200):
    users = auth.list_users() if auth.is_admin(request.state.user) else []
    user_preferences = {account['id']: load_preferences(account['id']) for account in users}
    active_admin_count = sum(1 for account in users if account['role'] == 'admin' and account['is_active'])
    with db.connect() as conn:
        if auth.is_admin(request.state.user):
            query = '''SELECT a.created_at,a.event,a.installation_id,u.username AS actor_username
                       FROM audit_events a LEFT JOIN users u ON u.id=a.actor
                       ORDER BY a.id DESC LIMIT 30'''
            events = [dict(row) for row in conn.execute(query)]
        else:
            query = '''SELECT a.created_at,a.event,a.installation_id,u.username AS actor_username
                       FROM audit_events a LEFT JOIN users u ON u.id=a.actor
                       WHERE a.actor=? ORDER BY a.id DESC LIMIT 30'''
            events = [dict(row) for row in conn.execute(query, (request.state.user['id'],))]
    error_keys = {
        'Username must be 1–80 printable characters without whitespace.': 'username_validation',
        'Invalid user role.': 'invalid_user_role', 'That username is already in use.': 'username_in_use',
        'The last active administrator cannot be demoted.': 'last_admin_demote',
        'The last active administrator cannot be disabled.': 'last_admin_disable',
        'You cannot disable your own account.': 'self_disable', 'User does not exist.': 'user_not_found',
        'Password does not meet the configured length policy.': 'password_policy',
    }
    response = render(request, 'settings.html', audit_events=events, users=users, user_preferences=user_preferences, active_admin_count=active_admin_count, user_notice=notice, user_error=error_keys.get(str(error), error), preferences=load_preferences(request.state.user['id']), status=status)
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    return response


def _require_admin(request):
    if not auth.is_admin(request.state.user):
        raise HTTPException(403, 'Administrator access is required.')


@router.post('/settings/preferences', response_class=HTMLResponse)
async def settings_preferences(request: Request):
    form = await form_data(request)
    values = load_preferences(request.state.user['id'])
    raw_country = str(form.get('home_country', '') or '').strip().upper()
    if raw_country and raw_country not in {'XX', 'T1'} and len(raw_country) == 2 and raw_country.isalpha():
        values['home_country'] = raw_country
    else:
        values.pop('home_country', None)
    values['team_profile'] = {'author': str(form.get('document_author',''))[:160], 'contacts': []}
    for name, role in zip(form.getlist('contact_name'), form.getlist('contact_role')):
        if str(name).strip(): values['team_profile']['contacts'].append({'name': str(name)[:160], 'role': str(role)[:160]})
    save_preferences(request.state.user['id'], values)
    return RedirectResponse('/settings', status_code=303)


@router.post('/settings/users/{user_id}/preferences', response_class=HTMLResponse)
async def settings_user_preferences(request: Request, user_id: str):
    """Allow administrators to maintain the optional office country for a user."""
    _require_admin(request)
    form = await form_data(request)
    try:
        values = load_preferences(user_id)
        raw_country = str(form.get('home_country', '') or '').strip().upper()
        if raw_country and raw_country not in {'XX', 'T1'} and len(raw_country) == 2 and raw_country.isalpha():
            values['home_country'] = raw_country
        else:
            values.pop('home_country', None)
        save_preferences(user_id, values)
    except (ValueError, OSError):
        return _settings_response(request, error='User does not exist.', status=400)
    return RedirectResponse('/settings', status_code=303)

@router.post('/settings/users/create', response_class=HTMLResponse)
async def settings_user_create(request: Request):
    _require_admin(request)
    form = await form_data(request)
    try:
        user, temporary = await run_in_threadpool(auth.create_user, str(form.get('username', '')), str(form.get('role', 'installer')), request.state.user['id'], str(form.get('password', '')) or None)
        return _settings_response(request, notice={'username': user['username'], 'password': temporary})
    except ValueError as exc:
        return _settings_response(request, error=str(exc), status=400)


@router.post('/settings/users/{user_id}/role', response_class=HTMLResponse)
async def settings_user_role(request: Request, user_id: str):
    _require_admin(request)
    form = await form_data(request)
    try:
        await run_in_threadpool(auth.set_user_role, user_id, str(form.get('role', '')), request.state.user['id'])
    except ValueError as exc:
        return _settings_response(request, error=str(exc), status=400)
    return RedirectResponse('/settings', status_code=303)


@router.post('/settings/users/{user_id}/status', response_class=HTMLResponse)
async def settings_user_status(request: Request, user_id: str):
    _require_admin(request)
    form = await form_data(request)
    try:
        await run_in_threadpool(auth.set_user_active, user_id, str(form.get('active', '0')).lower() in {'1', 'true', 'yes', 'on'}, request.state.user['id'])
    except ValueError as exc:
        return _settings_response(request, error=str(exc), status=400)
    return RedirectResponse('/settings', status_code=303)


@router.post('/settings/users/{user_id}/reset-password', response_class=HTMLResponse)
async def settings_user_reset_password(request: Request, user_id: str):
    _require_admin(request)
    form = await form_data(request)
    try:
        username, temporary = await run_in_threadpool(auth.admin_reset_password, user_id, request.state.user['id'])
        return _settings_response(request, notice={'username': username, 'password': temporary})
    except ValueError as exc:
        return _settings_response(request, error=str(exc), status=400)


@router.get('/language/{lang}')
def set_language(request: Request, lang: str):
    if lang not in {'en', 'pt'}:
        raise HTTPException(404, 'Unsupported language.')
    target = request.query_params.get('next', '/')
    if not target.startswith('/') or target.startswith('//'):
        target = '/'
    response = RedirectResponse(target, status_code=303)
    response.set_cookie('sasone_lang', lang, max_age=31536000, secure=config.COOKIE_SECURE, httponly=False, samesite='lax')
    return response


@router.get('/health')
def health(request: Request):
    worker = request.app.state.worker
    return {'status': 'ok' if worker.thread and worker.thread.is_alive() else 'starting'}


@router.post('/installations')
async def upload(request: Request):
    async with request.app.state.write_lock:
        return await _upload(request)


async def _upload(request):
    form = await form_data(request)
    platform = str(form.get('platform','viya4'))
    if platform not in PLATFORMS:
        raise HTTPException(400, 'Select SAS Viya 4 or SAS 9.4 Linux.')
    incoming = sum(item.size or 0 for _,item in form.multi_items() if isinstance(item,UploadFile))
    await run_in_threadpool(_admit, incoming)
    uploads = [item for key in ('archive','collections') for item in form.getlist(key) if isinstance(item,UploadFile) and item.filename]
    project_upload = form.get('project_zip')
    if not uploads and not (platform == 'viya4' and isinstance(project_upload, UploadFile) and project_upload.filename):
        raise HTTPException(400, 'Select at least one collection or a Viya deployment project.')
    display_upload = uploads[0] if uploads else project_upload
    ident = db.create(request.state.workspace, str(form.get('name','')).strip()[:160] or filename(display_upload.filename),
        filename(display_upload.filename), owner_id=request.state.user['id'], platform=platform)
    folder = config.DATA_DIR/ident/'input'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        collections, _ = await collection_uploads(form, folder, platform)
        answers, attachments = {}, {}
        if platform == 'viya4':
            from ..platform_service import validate_web_answer
            for key in (*NEW_VIYA_REQUIRED_KEYS, *NEW_VIYA_OPTIONAL_KEYS):
                values = form.getlist(key) if hasattr(form, 'getlist') else [form.get(key)]
                value = '\n'.join(str(item).strip() for item in values if item is not None and str(item).strip())
                if key == 'deployment.environment':
                    value = _other_answer(form, key)
                if value:
                    try:
                        validate_web_answer('viya4', key, value, '')
                    except ValueError as exc:
                        raise HTTPException(400, str(exc)) from exc
                    answers[key] = {'value': value, 'source': 'Initial portal questionnaire'}
            if 'cluster.availability_zone_scope' not in answers:
                answers['cluster.availability_zone_scope'] = {'value': '0', 'source': 'Portal default'}
            ia_value = str(answers.get('cluster.infrastructure_as_code', {}).get('value', '')).strip().casefold()
            if ia_value not in {'yes', 'sim', 'true', '1'}:
                answers.pop('cluster.infrastructure_as_code_owner', None)
            for key, value in _tabular_answers(form).items() :
                answers[key] = {'value': value, 'source': 'Initial portal questionnaire'}
            answers, attachments = await supplementary(form, folder, answers, attachments)
            from ..platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
            for key in PORTAL_EXCLUDED_KEYS:
                answers.pop(key, None)
            collections, attachments = _promote_project_zip(collections, folder, attachments)
        elif isinstance(form.get('excel'), UploadFile) and form['excel'].filename:
            raise HTTPException(400, 'SAS 9.4 uses the web editor. Excel import is not available here.')
        elif platform == 'sas94':
            if any(str(form.get(key, '') or '').strip() or any(name.startswith(key + '__') for name, _ in form.multi_items())
                   for key in SAS94_PORTAL_KEYS):
                for key in SAS94_PORTAL_KEYS:
                    value = _other_answer(form, key) if key == 'deployment.environment' else str(form.get(key, '') or '').strip()
                    if key in {'engagement.customer_contacts','engagement.sas_contacts','document.distribution'}:
                        value = _sas94_tabular_answers(form).get(key, '')
                    if value:
                        answers[key] = {'value': value, 'source': 'Initial portal questionnaire'}
        await optional_logo(form, folder, attachments)
        catalogue_values = {}
        for field, column in (('customer.name', 'customer'), ('deployment.environment', 'environment')):
            value = str(answers.get(field, {}).get('value', '')).strip()
            if value:
                catalogue_values[column] = value
        db.update_revision(ident, 0, owner_id=request.state.user['id'], answers=answers, attachments=attachments,
                           collections=collections, state='queued', stage='queued', **catalogue_values)
    except Exception:
        current = db.get(ident, include_extracted=False)
        if current and current.get('state') != 'queued' and not current.get('versions'):
            db.update(ident, state='error', lifecycle='deleted', error='The upload did not complete. Correct the sources and try again.')
            shutil.rmtree(config.DATA_DIR / ident, ignore_errors=True)
        else:
            db.update(ident, state='error', error='The upload did not complete. Correct the sources and try again.')
        raise
    db.audit('installation.created',actor=request.state.user['id'],installation_id=ident,
             details={'platform':platform,'source_count':len(collections)})
    return RedirectResponse('/installations/'+ident, status_code=303)


def _processing_progress(job, lang='en'):
    state = job['state']
    titles = {
        'queued': 'Queued for processing' if lang == 'en' else 'Em fila para processamento',
        'regenerate': 'Queued for a new version' if lang == 'en' else 'Em fila para nova versão',
        'receiving': 'Receiving files' if lang == 'en' else 'A receber ficheiros',
        'editing': 'Saving information' if lang == 'en' else 'A guardar informação',
        'extracting': 'Validating and extracting collections' if lang == 'en' else 'A validar e extrair recolhas',
        'generating': 'Generating the Word report' if lang == 'en' else 'A gerar o relatório Word',
    }
    title = titles.get(state, '')
    elapsed = None
    if state in {'extracting', 'generating'}:
        title = {
            'starting': 'Starting collection processing' if lang == 'en' else 'A iniciar o processamento da recolha',
            'verification': 'Verifying Word confidentiality and integrity' if lang == 'en' else 'A verificar a confidencialidade e a integridade do Word',
            'evidence': 'Saving version evidence' if lang == 'en' else 'A guardar a evidência da versão',
            'publication': 'Publishing the Word report' if lang == 'en' else 'A publicar o relatório Word',
            'publication_recovery': 'Recovering the Word publication' if lang == 'en' else 'A recuperar a publicação Word',
        }.get(job.get('stage'), title)
        started = (job.get('progress') or {}).get('started_at')
        if started:
            seconds = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds()))
            minutes, seconds = divmod(seconds, 60)
            elapsed = f'{minutes}:{seconds:02d}'
    return {'stage_label': title, 'elapsed': elapsed}


def _simplified_editor(job, lang='pt'):
    # Viya uses the existing resolved questionnaire catalogue. SAS 9.4 keeps a
    # small cover editor and deliberately avoids the expensive technical review
    # structures that the simplified page does not display.
    if job.get('platform') == 'viya4':
        return field_groups(job, lang=lang)
    from dataclasses import asdict
    from ..questionnaire import Field
    answers = job.get('answers') or {}
    labels = ({'customer.name':'Customer name','deployment.environment':'Environment','document.author':'Report author',
              'engagement.dates':'Engagement dates',
              'engagement.customer_contacts':'Customer personnel','engagement.sas_contacts':'SAS personnel',
              'document.distribution':'Document distribution'} if lang == 'en' else
              {'customer.name':'Nome do cliente','deployment.environment':'Ambiente','document.author':'Autor do relatório',
              'engagement.dates':'Datas do engagement',
              'engagement.customer_contacts':'Intervenientes do cliente','engagement.sas_contacts':'Intervenientes SAS',
              'document.distribution':'Distribuição do documento'})
    fields, records = [], {}
    schemas = {}
    keys = SAS94_PORTAL_KEYS
    for key in keys:
        answer = answers.get(key, {})
        value = answer.get('value','') if isinstance(answer, dict) else answer
        field = Field(key, labels[key], 'SAS 9.4 report details' if key in {'customer.name','deployment.environment','document.author'} else 'Optional details', optional=key not in {'customer.name','deployment.environment'})
        if key in {'engagement.customer_contacts','engagement.sas_contacts'}:
            from ..platforms.viya4.fields import TABLE_SCHEMAS, ROLE_CHOICES
            schema_key = key
            table_schema = TABLE_SCHEMAS.get(schema_key)
            role_choices = list(ROLE_CHOICES)
        elif key == 'document.distribution':
            from ..platforms.viya4.fields import TABLE_SCHEMAS
            table_schema = TABLE_SCHEMAS['document.distribution_history']
            role_choices = []
        else:
            table_schema = None
            role_choices = []
        fields.append(field); records[key] = {'value': value or '', 'status':'provided' if value else 'missing', 'source': answer.get('source','') if isinstance(answer,dict) else ''}
        schemas[key] = (table_schema, role_choices)
    groups = {}
    for field in fields:
        group = field.group
        descriptor = {**asdict(field), 'required': not field.optional, 'readonly': False, 'depends_visible': True, 'choices': []}
        table_schema, role_choices = schemas.get(field.key, (None, []))
        if table_schema:
            descriptor['table_schema'] = table_schema
            descriptor['role_choices'] = role_choices
        groups.setdefault(group, []).append({'field': descriptor, 'record': records[field.key], 'answer': answers.get(field.key,{}) if isinstance(answers.get(field.key,{}),dict) else {'value':answers.get(field.key,'')}})
    return groups, records, [asdict(field) for field in fields]


def _detail(request, job, *, submitted=None, conflict=False, validation_error=None):
    groups, records, fields = _simplified_editor(job, getattr(request.state, 'lang', 'en'))
    # Keep the lightweight questionnaire editor while exposing the complete
    # persisted evidence catalogue in the read-only conflict panel.  The two
    # catalogues have different purposes and must not overwrite one another.
    evidence_records, evidence_fields = records, fields
    if job.get('platform') in {'viya4', 'sas94'}:
        from dataclasses import asdict
        native_fields, native_records = fields_and_records(job)
        evidence_records = native_records
        evidence_fields = [asdict(item) for item in native_fields]
    notices = _detail_notices(job, getattr(request.state, 'lang', 'en'))
    response = render(request, 'detail.html', job=job, progress=_processing_progress(job, getattr(request.state, 'lang', 'en')), groups=groups, records=records, fields=fields,
        evidence_records=evidence_records, evidence_fields=evidence_fields,
        summary=installation_summary(job), submitted=submitted or {}, conflict=conflict,
        validation_error=validation_error, environment_choices=ENVIRONMENT_CHOICES,
        pending=sum(item['record'].get('status') in {'missing','review','not_found','conflict'} for items in groups.values() for item in items),
        notices=notices)
    if conflict:
        response.status_code = 409
    elif validation_error:
        response.status_code = 400
    return response


def _detail_notices(job, lang):
    """Derive non-blocking readiness notices from persisted metadata only."""
    result = {'readiness': None, 'stale_collector': None, 'missing_hosts': []}
    extracted = job.get('extracted') or {}
    if job.get('state') == 'ready' and job.get('versions'):
        fields = (extracted.get('_web_coverage') or {}).get('fields', [])
        if fields:
            pending = [row for row in fields if row.get('status') in {'missing', 'review', 'not_found', 'conflict'}]
            from .field_labels import sas94_field_label
            labels = [sas94_field_label(row, extracted.get('hosts', [])) for row in pending[:5]]
            result['readiness'] = {'confirmed': max(0, len(fields) - len(pending)), 'pending': len(pending),
                                   'fields': labels}
    if job.get('platform') == 'sas94':
        from ..collector_download import package as collector_package
        current_name = collector_package()[0]
        current_version = tuple(int(part) for part in current_name.rsplit('_v', 1)[1][:-7].split('.'))
        versions = []
        for package in (extracted.get('collection_packages') or []):
            value = str(package.get('collector_version') or '')
            match = __import__('re').search(r'\d+\.\d+\.\d+', value)
            if match:
                versions.append((tuple(int(part) for part in match.group().split('.')), value))
        older = sorted({value for version, value in versions if version < current_version})
        if older:
            result['stale_collector'] = {'current': current_name.rsplit('_v', 1)[1][:-7], 'versions': older}
        def aliases(*values):
            result = set()
            for value in values:
                normalized = str(value or '').strip().casefold().rstrip('.')
                if normalized:
                    result.add(normalized)
                    result.add(normalized.split('.', 1)[0])
            return result
        uploaded = set()
        for package in extracted.get('collection_packages') or []:
            uploaded.update(aliases(package.get('hostname'), package.get('fqdn'), package.get('collection_host')))
        for source in extracted.get('sources') or []:
            uploaded.update(aliases(source.get('collection_host'), source.get('hostname'), source.get('fqdn')))
        # Older archives can lack package/source host metadata. There is no
        # defensible missing-server claim in that case.
        if uploaded:
            missing = []
            for item in extracted.get('hosts', []):
                host_aliases = aliases(item.get('hostname'), item.get('fqdn'))
                display = str(item.get('fqdn') or item.get('hostname') or '').strip().rstrip('.')
                if display and host_aliases and not (host_aliases & uploaded):
                    missing.append(display)
            result['missing_hosts'] = sorted(set(missing))
    return result


@router.post('/installations/{ident}/delete')
async def delete_installation(request: Request, ident: str):
    async with request.app.state.write_lock:
        job = own_job(request, ident, include_extracted=False)
        await form_data(request)
        if job.get('state') in BUSY:
            raise HTTPException(409, 'This installation is still being processed.')
        with db.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            current = conn.execute("SELECT state,lifecycle FROM installations WHERE id=? AND owner_id=? AND lifecycle='active'", (ident, request.state.user['id'])).fetchone()
            if not current:
                raise HTTPException(404, 'This installation is not available for your account.')
            if current['state'] in BUSY:
                raise HTTPException(409, 'This installation is still being processed.')
            conn.execute("UPDATE installations SET lifecycle='deleted',updated_at=? WHERE id=?", (db.now(), ident))
            db.audit('installation.deleted', actor=request.state.user['id'], installation_id=ident, conn=conn)
        shutil.rmtree(config.DATA_DIR / ident, ignore_errors=True)
    return RedirectResponse('/installations', status_code=303)


@router.get('/installations/{ident}', response_class=HTMLResponse)
def detail(request: Request, ident: str):
    return _detail(request, own_job(request, ident))


@router.get('/installations/{ident}/compare', response_class=HTMLResponse)
def compare_versions(request: Request, ident: str):
    from ..version_compare import load_snapshot, compare
    job = own_job(request, ident, include_extracted=False)
    versions = job['versions']
    if len(versions) < 2:
        raise HTTPException(404, 'Two published versions are required.')
    selected = []
    for key, default in [('from', versions[1]), ('to', versions[0])]:
        raw = request.query_params.get(key, str(default['number']))
        if not re.fullmatch(r'[1-9][0-9]{0,8}', raw):
            raise HTTPException(400, 'Invalid version number.')
        selected.append(_version(job, int(raw)))
    base, target = selected
    if base['number'] == target['number']:
        raise HTTPException(400, 'Select two different versions.')
    def read_version(version):
        directory = contained(config.DATA_DIR / ident / 'reports', version['filename']).parent
        return load_snapshot(directory, version, job['platform'])
    before, after = read_version(base), read_version(target)
    groups, totals = compare(before, after)
    return render(request, 'compare.html', job=job, base=base, target=target, groups=groups,
                  before=before, after=after, totals=totals, show_all=request.query_params.get('show')=='all')


@router.get('/installations/{ident}/status')
def status(request: Request, ident: str):
    job = own_job(request, ident, include_extracted=False)
    return {**{key: job.get(key) for key in ('state','generation','error','stage','heartbeat','revision')},
            **_processing_progress(job, getattr(request.state, 'lang', 'en'))}


async def _edit(request, ident, generate):
    async with request.app.state.write_lock:
        return await _edit_locked(request, ident, generate)


async def _edit_locked(request, ident, generate, append_schema=None):
    job = own_job(request, ident)
    form = await form_data(request)
    revision = _revision(form)
    # Preserve submitted values in the response; never reapply stale changes automatically.
    submitted = {key: str(value) for key, value in form.multi_items() if not isinstance(value, UploadFile) and key != 'csrf'}
    if revision != job['revision'] or job['state'] in BUSY:
        return _detail(request, job, submitted=submitted, conflict=True)
    answers = deepcopy(job['answers'])
    if job['platform'] == 'viya4':
        from ..platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
        for key in PORTAL_EXCLUDED_KEYS:
            answers.pop(key, None)
    fields, records = fields_and_records(job)
    tabular = _tabular_answers(form) if job['platform'] == 'viya4' else {}
    if job['platform'] == 'sas94':
        tabular = _sas94_tabular_answers(form)
        for key in SAS94_PORTAL_KEYS:
            if key == 'deployment.environment':
                value = _other_answer(form, key)
            elif key in tabular:
                value = tabular[key]
            else:
                value = str(form.get(key, '') or '').strip()
            if value or key in form or key in tabular:
                answers[key] = {'value': value, 'source': 'Web portal questionnaire'}
    if job['platform'] == 'viya4':
        from ..platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
        submitted_excluded = {key for key in PORTAL_EXCLUDED_KEYS if key in form or 'note:' + key in form or 'clear:' + key in form}
        if submitted_excluded:
            return _detail(request, job, submitted=submitted, validation_error='This field is filled exclusively from collection evidence and does not accept a manual answer.')
    for field in fields:
        key = field.key
        if key not in form and key not in tabular and 'note:'+key not in form and 'clear:'+key not in form:
            continue
        previous = answers.get(key, {})
        previous = deepcopy(previous) if isinstance(previous,dict) else {'value': previous}
        submitted_values = form.getlist(key) if hasattr(form, 'getlist') else []
        if job['platform'] in {'sas94', 'viya4'} and key == 'deployment.environment':
            submitted_values = [_other_answer(form, key)]
        if key in tabular:
            submitted_values = [tabular[key]]
        if key in tabular:
            value = tabular[key]
        else:
            value = ('\n'.join(str(item).strip() for item in submitted_values if str(item).strip())
                     if len(submitted_values) > 1 else str(submitted_values[0]).strip()
                     if key == 'deployment.environment' and submitted_values else str(form.get(key, previous.get('value',''))).strip())
        if getattr(field, 'input_type', '') == 'multiselect':
            value = '\n'.join(str(item).strip() for item in submitted_values if str(item).strip())
        note = str(form.get('note:'+key, previous.get('note',''))).strip()
        from ..platform_service import source_controlled
        if (source_controlled(job['platform'],key) or records.get(key,{}).get('editable') is False
                or records.get(key,{}).get('method') == 'template_standard') and key in form:
            if value not in {'',str(records.get(key,{}).get('value') or ''),str(previous.get('value') or '')}:
                return _detail(request,job,submitted=submitted,validation_error=('This field depends on verified evidence or controlled text. Correct the sources or add a note.' if getattr(request.state, 'lang', 'en') == 'en' else 'Este campo depende de evidência verificada ou de texto controlado. Corrija as fontes ou acrescente uma nota.'))
            value = str(previous.get('value') or '')
        if len(value)>12000 or len(note)>4000:
            return _detail(request, job, submitted=submitted, validation_error='Uma resposta ou nota excede o limite permitido.')
        from ..platform_service import validate_web_answer
        try:
            validate_web_answer(job['platform'],key,value,note,job.get('extracted'))
        except ValueError as exc:
            return _detail(request, job, submitted=submitted, validation_error=str(exc))
        clear = form.get('clear:'+key) == '1'
        if not value and not note and not clear and not previous:
            continue
        old_value, old_note = previous.get('value', ''), previous.get('note', '')
        old_source = deepcopy(previous.get('source'))
        # Empty optional form fields preserve previous data. Clearing is explicit.
        if value or clear:
            previous['value'] = '' if clear else value
        if note or form.get('clear_note:'+key) == '1':
            previous['note'] = '' if form.get('clear_note:'+key) == '1' else note
        if previous.get('value', '') != old_value:
            previous.setdefault('response_history', []).append({'value': old_value, 'note': old_note,
                'changed_at': db.now(), 'source': old_source})
            previous.update(provided_by=request.state.user['username'], provided_at=db.now(),
                source='Web · ' + request.state.user['username'] + ' · revisão ' + str(revision + 1))
        if previous.get('note', '') != old_note:
            previous['note_source'] = {'type':'web_note', 'actor':request.state.user['username'], 'at':db.now()}
        if 'resolution:'+key in form:
            decision = str(form['resolution:'+key]) or 'unresolved'
            if decision not in {'manual','observed','unresolved'}:
                return _detail(request, job, submitted=submitted, validation_error='The selected decision is invalid.')
            if decision != 'unresolved' and not note:
                return _detail(request, job, submitted=submitted, validation_error='Explain the decision when resolving an evidence conflict.')
            previous.update(decision=decision, decision_reason=note)
        if form.get('confirm_scope:'+key) == '1':
            previous['scope_review_required'] = False
        answers[key] = previous
    if append_schema:
        row_id = 'manual-' + secrets.token_hex(12)
        for column in append_schema['columns']:
            answers[column['field']+'@row:'+row_id] = {'value':'','note':'',
                'provided_by':request.state.user['username'],'provided_at':db.now(),
                'web_table':append_schema['id'],'web_label':column['label'], 'web_row':row_id,
                'source':'Linha acrescentada na web · '+request.state.user['username']}
    folder = config.DATA_DIR/ident/'input'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        incoming = sum(item.size or 0 for _,item in form.multi_items() if isinstance(item,UploadFile))
        if generate or incoming:
            await run_in_threadpool(_admit, incoming)
        collections, source_changed = await collection_uploads(form, folder, job['platform'], job['collections'])
        attachments = deepcopy(job['attachments'])
        if job['platform'] == 'viya4':
            answers, attachments = await supplementary(form, folder, answers, attachments)
            from ..platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
            for key in PORTAL_EXCLUDED_KEYS:
                answers.pop(key, None)
            collections, attachments = _promote_project_zip(collections, folder, attachments)
            await optional_logo(form, folder, attachments)
        else:
            await optional_logo(form, folder, attachments)
    except HTTPException as exc:
        return _detail(request,job,submitted=submitted,validation_error=str(exc.detail))
    if source_changed and job['platform'] == 'sas94':
        for value in answers.values():
            if isinstance(value,dict):
                value['scope_review_required'] = True
    name = str(form.get('installation_name', job['name'])).strip()[:160] or job['name']
    values = dict(answers=answers, attachments=attachments, collections=collections, name=name,
        customer=str(answers.get('customer.name', {}).get('value', job.get('customer', ''))).strip(),
        environment=str(answers.get('deployment.environment', {}).get('value', job.get('environment', ''))).strip(),
        state='queued' if generate else ('ready' if job.get('extracted') else 'error'),
        stage='queued' if generate else 'saved', expires_at=db.expiry(), error=None)
    if not db.update_revision(ident, revision, owner_id=request.state.user['id'], **values):
        return _detail(request, own_job(request,ident), submitted=submitted, conflict=True)
    db.audit('report.queued' if generate else 'installation.saved',actor=request.state.user['id'],
             installation_id=ident,details={'revision':revision+1,'source_count':len(collections)})
    return RedirectResponse('/installations/'+ident, status_code=303)


@router.post('/installations/{ident}/generate')
async def regenerate(request: Request, ident: str):
    return await _edit(request, ident, True)


@router.post('/installations/{ident}/save')
async def save_answers(request: Request, ident: str):
    return await _edit(request, ident, False)


@router.post('/installations/{ident}/rows')
async def append_row(request: Request, ident: str):
    async with request.app.state.write_lock:
        job = own_job(request, ident)
        form = await form_data(request)
        revision = _revision(form)
        submitted = {key:str(value) for key,value in form.multi_items() if not isinstance(value,UploadFile) and key!='csrf'}
        if job['platform'] != 'sas94':
            raise HTTPException(404, 'Additional rows apply to the SAS 9.4 editor.')
        if revision != job['revision'] or job['state'] in BUSY:
            return _detail(request,job,submitted=submitted,conflict=True)
        from ..platforms.sas94.web_editing import row_schema
        try:
            schema = row_schema(job.get('extracted') or {}, str(form.get('table','')),
                                str(form.get('host','')).strip() or None)
        except ValueError:
            return _detail(request,job,submitted=submitted,validation_error=('Select a table and, when applicable, a machine identified in the sources.' if getattr(request.state, 'lang', 'en') == 'en' else 'Selecione uma tabela e, quando aplicável, uma máquina identificada nas fontes.'))
        return await _edit_locked(request,ident,False,append_schema=schema)


@router.get('/installations/{ident}/answers.json')
def answers_json(request: Request, ident: str):
    job = own_job(request, ident)
    extracted = job.get('extracted') or {}
    context = {'namespace':extracted.get('summary',{}).get('namespace')}
    if job['platform']=='viya4':
        context['order_number'] = extracted.get('facts',{}).get('software.order_number',{}).get('value')
    context = {key:value for key,value in context.items() if value}
    return JSONResponse({'schema':'viyadocsas-answers-v1','platform':job['platform'],
        'installation_id':ident,'revision':job['revision'],
        'context': context,
        'answers':job['answers']},
        headers={'Content-Disposition':'attachment; filename="answers.json"'})


@router.get('/installations/{ident}/complement.xlsx')
def download_workbook(request: Request, ident: str):
    job = own_job(request, ident)
    if job['platform'] != 'viya4':
        raise HTTPException(404, 'This compatibility option applies to Viya installations.')
    return Response(export_workbook(job['answers'], resolve(job['extracted'], job['answers'])),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition':'attachment; filename="informacao-complementar.xlsx"'})


def _version(job, version):
    row = next((value for value in job['versions'] if value['number']==version), None)
    if not row:
        raise HTTPException(404, 'This version is not available.')
    return row


def _report_download_name(job, version, extension):
    def answer_value(key):
        answer = (job.get('answers') or {}).get(key, {})
        return answer.get('value', '') if isinstance(answer, dict) else answer
    extracted = job.get('extracted') or {}
    facts = extracted.get('facts') or {}
    def fact_value(key):
        value = facts.get(key, {}) if isinstance(facts, dict) else {}
        return value.get('value', '') if isinstance(value, dict) else value
    summary = extracted.get('summary') or {}
    customer = str(job.get('customer') or answer_value('customer.name') or fact_value('customer.name') or summary.get('customer') or '').strip()
    environment = str(job.get('environment') or answer_value('deployment.environment') or fact_value('deployment.environment') or summary.get('environment') or '').strip()
    if not customer:
        customer = str(job.get('name') or 'Installation').strip()
    def clean(value):
        value = ''.join(ch for ch in str(value) if ord(ch) >= 32 and ord(ch) != 127)
        for char in '/\\:*?"<>|': value = value.replace(char, '-')
        return ' '.join(value.split()).strip(' .') or 'Installation'
    platform_label = 'SAS® 9.4' if job.get('platform') == 'sas94' else 'SAS® Viya 4'
    result = f'{platform_label} {clean(customer)}'
    if environment:
        result += ' - ' + clean(environment)
    result += f' - Post-Engagement Implementation Report v{int(version)}.00.{extension}'
    return result


def _validated_report_bytes(request, ident, version):
    """Return the validated DOCX and PDF bytes for one owned version."""
    job = own_job(request, ident, include_extracted=False)
    found = _version(job, version)
    report = contained(config.DATA_DIR / ident / 'reports', found['filename'])
    if not report.is_file():
        raise HTTPException(404, 'The file for this version is not available.')
    pdf_path = report.with_name('report.pdf')
    if not pdf_path.is_file():
        raise HTTPException(404, 'The PDF for this version is not available.')
    from ..documents.integrity import DocxIntegrityError, validate_docx_integrity
    from ..documents.pdf import validate_pdf
    manifest = found.get('manifest') or {}
    try:
        sas94 = job['platform'] == 'sas94'
        docx = report.read_bytes() if sas94 else report.read_bytes()
        integrity = validate_docx_integrity(docx, require_core_timestamps=sas94)
        expected_docx = [item for item in manifest.get('files', []) if item.get('path') == 'report.docx']
        if manifest and (manifest.get('installation_id') != ident or manifest.get('number') != version
                or len(expected_docx) != 1 or expected_docx[0].get('size') != len(docx)
                or expected_docx[0].get('sha256') != integrity['document_sha256']):
            raise ValueError('Publication manifest mismatch')
        pdf = pdf_path.read_bytes()
        checked_pdf = validate_pdf(pdf_path)
        expected_pdf = [item for item in manifest.get('files', []) if item.get('path') == 'report.pdf']
        if (len(expected_pdf) != 1 or expected_pdf[0].get('size') != len(pdf)
                or expected_pdf[0].get('sha256') != checked_pdf['pdf_sha256']):
            raise ValueError('Publication PDF manifest mismatch')
    except (DocxIntegrityError, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(409, 'The report integrity could not be confirmed. Generate a new version.') from None
    return job, found, docx, pdf


def _content_disposition(download_name):
    ascii_name = download_name.replace('®', '')
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8\'\'{quote(download_name)}"


@router.get('/installations/{ident}/reports/{version}.pdf')
def download_pdf_report(request: Request, ident: str, version: str):
    """Download the PDF generated from the same immutable DOCX publication."""
    job = own_job(request, ident, include_extracted=False)
    try:
        version_number = int(version)
    except ValueError:
        raise HTTPException(404, 'This version is not available.') from None
    found = _version(job, version_number)
    report = contained(config.DATA_DIR/ident/'reports', found['filename'])
    path = report.with_name('report.pdf')
    if not path.is_file():
        raise HTTPException(404, 'The PDF for this version is not available.')
    from ..documents.pdf import validate_pdf
    try:
        checked = validate_pdf(path)
        manifest = found.get('manifest') or {}
        expected = [item for item in manifest.get('files', []) if item.get('path') == 'report.pdf']
        if (len(expected) != 1 or expected[0].get('size') != path.stat().st_size
                or expected[0].get('sha256') != checked['pdf_sha256']):
            raise ValueError('Publication PDF manifest mismatch')
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(409, 'The PDF integrity could not be confirmed. Generate a new version.') from None
    download_name = _report_download_name(job, version_number, 'pdf')
    return FileResponse(path, media_type='application/pdf',
                        headers={'Content-Disposition': _content_disposition(download_name), 'X-Artifact-Policy': found.get('confidentiality_policy') or 'legacy-unverified'})


@router.get('/installations/{ident}/reports/{version}.zip')
def download_report_bundle(request: Request, ident: str, version: str):
    try:
        version_number = int(version)
    except ValueError:
        raise HTTPException(404, 'This version is not available.') from None
    job, found, docx, pdf = _validated_report_bytes(request, ident, version_number)
    payload = BytesIO()
    with ZipFile(payload, 'w', compression=ZIP_DEFLATED) as bundle:
        bundle.writestr(_report_download_name(job, version_number, 'docx'), docx)
        bundle.writestr(_report_download_name(job, version_number, 'pdf'), pdf)
    bundle_name = _report_download_name(job, version_number, 'zip')
    return Response(payload.getvalue(), media_type='application/zip', headers={
        'Content-Disposition': _content_disposition(bundle_name),
        'X-Artifact-Policy': found.get('confidentiality_policy') or 'legacy-unverified',
    })



@router.get('/installations/{ident}/reports/{version}')
def download_report(request: Request, ident: str, version: int):
    job = own_job(request, ident, include_extracted=False)
    found = _version(job, version)
    path = contained(config.DATA_DIR/ident/'reports', found['filename'])
    if not path.is_file():
        raise HTTPException(404, 'The file for this version is not available.')
    from ..documents.integrity import DocxIntegrityError, validate_docx_integrity
    manifest = found.get('manifest') or {}
    try:
        # Serve the validated SAS 9.4 snapshot, without reopening its path.
        sas94 = job['platform'] == 'sas94'
        snapshot = path.read_bytes() if sas94 else None
        integrity = (validate_docx_integrity(snapshot, require_core_timestamps=True)
                     if sas94 else validate_docx_integrity(path))
        if sas94 and manifest['document_integrity']['document_sha256'] != integrity['document_sha256']:
            raise ValueError('Publication integrity mismatch')
        if manifest:
            expected = [item for item in manifest.get('files', []) if item.get('path') == 'report.docx']
            if (manifest.get('installation_id') != ident or manifest.get('number') != version
                    or len(expected) != 1 or expected[0].get('size') != (len(snapshot) if sas94 else path.stat().st_size)
                    or expected[0].get('sha256') != integrity['document_sha256']):
                raise ValueError('Publication manifest mismatch')
    except (DocxIntegrityError, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(409, 'The report integrity could not be confirmed. Generate a new version.') from None
    download_name = _report_download_name(job, version, 'docx')
    media_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    headers = {'X-Artifact-Policy': found.get('confidentiality_policy') or 'legacy-unverified'}
    if sas94:
        headers['Content-Disposition'] = _content_disposition(download_name)
        return Response(snapshot, media_type=media_type, headers=headers)
    headers['Content-Disposition'] = _content_disposition(download_name)
    return FileResponse(path, media_type=media_type, headers=headers)


@router.get('/installations/{ident}/versions/{version}/provenance')
def download_provenance(request: Request, ident: str, version: int):
    job = own_job(request, ident, include_extracted=False)
    found = _version(job, version)
    report = contained(config.DATA_DIR/ident/'reports', found['filename'])
    path = report.parent/'provenance.json' if found.get('confidentiality_policy') else report.parent/f'v{version}-provenance.json'
    from ..json_storage import artifact_path
    path = artifact_path(path)
    if not path.is_file():
        raise HTTPException(404, 'Provenance for this version is not available.')
    headers = {'X-Artifact-Policy':'restricted-evidence-not-a-sanitized-delivery'}
    if path.suffix == '.gz':
        headers['Content-Encoding'] = 'gzip'
    return FileResponse(path, filename=f'provenance-v{version}.json', media_type='application/json', headers=headers)


@router.get('/installations/{ident}/collections/{collection_id}')
def download_collection(request: Request, ident: str, collection_id: str):
    job = own_job(request, ident, include_extracted=False)
    row = next((r for r in job['collections'] if r['id']==collection_id), None)
    if not row:
        raise HTTPException(404, 'This collection is not available.')
    return FileResponse(contained(config.DATA_DIR/ident/'input', row['stored']), filename=row['name'],
                        media_type='application/octet-stream', headers={'X-Artifact-Policy':'restricted-original'})


@router.get('/installations/{ident}/original')
def original(request: Request, ident: str):
    job = own_job(request, ident)
    if job['collections']:
        return download_collection(request, ident, job['collections'][-1]['id'])
    path = config.DATA_DIR/ident/'input'/'archive.tgz'
    if not path.is_file():
        raise HTTPException(404, 'The original file is not available.')
    return FileResponse(path, filename=job['archive_name'], media_type='application/gzip',
                        headers={'X-Artifact-Policy':'restricted-original'})


@router.get('/installations/{ident}/attachments/{kind}')
def download_attachment(request: Request, ident: str, kind: str):
    job = own_job(request, ident)
    attachment = job['attachments'].get(kind)
    if not attachment:
        raise HTTPException(404, 'The attachment is not available.')
    return FileResponse(contained(config.DATA_DIR/ident/'input', attachment['stored']), filename=attachment['name'],
        media_type='application/octet-stream', headers={'X-Artifact-Policy':'restricted-original'})
