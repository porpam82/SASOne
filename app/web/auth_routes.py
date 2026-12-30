"""Login, mandatory first password change, and session termination."""
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from .. import auth, config
from ..preferences import country
from .security import form_data

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent / 'templates')
from .i18n import translate as _translate, language
templates.env.globals['t'] = lambda key: _translate(key, 'en')


def _render(request, template, *, status=200, **context):
    from .i18n import translate, language
    lang = language(getattr(request.state, 'lang', 'en'))
    return templates.TemplateResponse(request=request, name=template,
        context={'csrf':request.state.csrf,'user':request.state.user,'password_min_length':config.AUTH_PASSWORD_MIN_LENGTH,'lang':lang,'t':lambda key: translate(key, lang),**context},status_code=status)


def _clear_session(response):
    response.delete_cookie(auth.SESSION_COOKIE,secure=config.COOKIE_SECURE,httponly=True,samesite='lax')


@router.get('/login')
def login_form(request: Request):
    if request.state.user:
        return RedirectResponse('/account/password' if request.state.user['must_change_password'] else '/',status_code=303)
    return _render(request,'login.html')


@router.post('/login')
async def login(request: Request):
    form=await form_data(request)
    user, token, retry=await run_in_threadpool(auth.login,str(form.get('username','')),str(form.get('password','')),
                                              request.client.host if request.client else None, country(request.headers.get('CF-IPCountry')))
    if not user:
        lang = language(getattr(request.state, 'lang', 'en'))
        response=_render(request,'login.html',status=429 if retry else 401,
                         error=_translate('sign_in_failed', lang))
        if retry:
            response.headers['Retry-After']=str(retry)
        return response
    # Re-authentication rotates the previous bearer even when it was valid.
    auth.logout(request.cookies.get(auth.SESSION_COOKIE,''))
    response=RedirectResponse('/account/password' if user['must_change_password'] else '/',status_code=303)
    response.set_cookie(auth.SESSION_COOKIE,token,max_age=config.AUTH_SESSION_ABSOLUTE_SECONDS,
                        httponly=True,secure=config.COOKIE_SECURE,samesite='lax')
    response.delete_cookie(auth.LOGIN_CSRF_COOKIE,secure=config.COOKIE_SECURE,httponly=True,samesite='lax')
    return response


@router.get('/account/password')
def password_form(request: Request):
    return _render(request,'password.html')


@router.post('/account/password')
async def password_change(request: Request):
    form=await form_data(request)
    new=str(form.get('new_password',''))
    valid=new==str(form.get('confirm_password','')) and await run_in_threadpool(
        auth.change_password,request.state.user['id'],str(form.get('current_password','')),new)
    if not valid:
        lang = language(getattr(request.state, 'lang', 'en'))
        return _render(request,'password.html',status=400,
                       error=_translate('password_change_failed', lang))
    response=RedirectResponse('/login',status_code=303)
    _clear_session(response)
    return response


@router.post('/logout')
async def logout(request: Request):
    await form_data(request)
    auth.logout(request.state.session_token)
    response=RedirectResponse('/login',status_code=303)
    _clear_session(response)
    return response
