'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const worldAccess = $('.world-access');
if (worldAccess) {
  const datasets = {network: JSON.parse(worldAccess.dataset.networkCountries || '{}'), team: JSON.parse(worldAccess.dataset.teamCountries || '{}')};
  const body = $('[data-map-breakdown]', worldAccess);
  const updateMap = mode => {
    $$('[data-map-mode]', worldAccess).forEach(button => {
      const active = button.dataset.mapMode === mode;
      button.classList.toggle('is-active', active); button.setAttribute('aria-pressed', String(active));
    });
    body.replaceChildren(...Object.entries(datasets[mode]).sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0])).map(([code,count]) => {
      const row = document.createElement('tr'); const country = document.createElement('td'); const total = document.createElement('td');
      country.textContent = code; total.textContent = String(count); row.append(country,total); return row;
    }));
    $$('[data-country-marker]', worldAccess).forEach(marker => {
      const code = marker.dataset.countryMarker;
      const count = Number(datasets[mode][code] || 0);
      marker.classList.toggle('is-active', count > 0);
      marker.setAttribute('aria-label', `${code}: ${count}`);
      const title = $('title', marker);
      if (title) title.textContent = `${code}: ${count}`;
    });
    const known = new Set($$('[data-country-marker]', worldAccess).map(marker => marker.dataset.countryMarker));
    const unknown = Object.entries(datasets[mode]).filter(([code, count]) => !known.has(code)).reduce((total, [, count]) => total + Number(count || 0), 0);
    const fallback = $('[data-country-marker="UNKNOWN"]', worldAccess);
    if (fallback) {
      fallback.classList.toggle('is-active', unknown > 0);
      fallback.setAttribute('aria-label', `UNKNOWN: ${unknown}`);
      const title = $('title', fallback);
      if (title) title.textContent = `UNKNOWN: ${unknown}`;
    }
    if (!body.children.length) { const row=document.createElement('tr'); row.innerHTML='<td>UNKNOWN</td><td>0</td>'; body.append(row); }
  };
  $$('[data-map-mode]', worldAccess).forEach(button => button.addEventListener('click', () => updateMap(button.dataset.mapMode)));
  updateMap('network');
}
const ui = key => (window.SASONE_UI?.[document.documentElement.lang] || window.SASONE_UI?.en || {})[key] || key;

const copyCredentials = $('[data-copy-credentials]');
if (copyCredentials) copyCredentials.addEventListener('click', async () => {
  const username = $('[data-temporary-username]')?.textContent || '';
  const password = $('[data-temporary-credential]')?.textContent || '';
  try {
    await navigator.clipboard.writeText(`${username || ''}${password ? `\n${password}` : ''}`.trim());
    copyCredentials.textContent = ui('copied');
  } catch (_) {
    copyCredentials.textContent = ui('copyFailed');
  }
});

// Equivalent mobile navigation: keyboard reachable when open, absent when closed.
const navigation = $('[data-navigation]');
const menuToggle = $('[data-menu-toggle]');
if (navigation && menuToggle) {
  const mobile = matchMedia('(max-width: 900px)');
  function setMenu(open, returnFocus = false) {
    navigation.classList.toggle('is-open', open);
    navigation.inert = mobile.matches && !open;
    menuToggle.setAttribute('aria-expanded', String(open));
    menuToggle.setAttribute('aria-label', open ? ui('closeNavigation') : ui('openNavigation'));
    if (returnFocus) menuToggle.focus();
  }
  menuToggle.addEventListener('click', () => {
    const open = menuToggle.getAttribute('aria-expanded') !== 'true';
    setMenu(open);
    if (open) $('a', navigation)?.focus();
  });
  mobile.addEventListener('change', () => setMenu(false));
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && menuToggle.getAttribute('aria-expanded') === 'true') setMenu(false, true); });
  document.addEventListener('click', event => { if (mobile.matches && !navigation.contains(event.target) && !menuToggle.contains(event.target)) setMenu(false); });
  setMenu(false);
}

// Do not submit hidden platform-incompatible controls.
const platform = $('[data-platform]');
if (platform) {
  const update = () => {
    const sas94 = platform.value === 'sas94';
    [['[data-sas94]', sas94], ['[data-viya]', !sas94], ['[data-viya-questionnaire]', !sas94]].forEach(([selector, visible]) => $$(selector).forEach(group => {
      group.hidden = !visible;
      $$('input, select, textarea', group).forEach(control => { control.disabled = !visible; });
    }));
    $$('[data-sas94-helper]').forEach(item => { item.hidden = !sas94; });
    $$('[data-viya-helper]').forEach(item => { item.hidden = sas94; });
    const archive = $('#archive');
    if (archive) {
      archive.accept = sas94 ? '.7z,.tar,.tar.gz,.tgz,.zip,.json' : '.tgz,.tar.gz,.zip';
      archive.dispatchEvent(new Event('collectionmodechange'));
    }
  };
  platform.addEventListener('change', update); update();
}
$$('[data-platform-choice]').forEach(choice => choice.addEventListener('change', () => {
  if (!choice.checked || !platform) return;
  platform.value = choice.value;
  platform.dispatchEvent(new Event('change', { bubbles: true }));
}));

$$('[data-collection-picker]').forEach(picker => {
  const zone = $('[data-dropzone]', picker);
  const input = $('input[type=file]', zone);
  const list = $('[data-file-list]', picker), error = $('[data-selection-error]', picker);
  let files = [...input.files];
  const update = () => {
    const transfer = new DataTransfer();
    files.forEach(file => transfer.items.add(file));
    input.files = transfer.files;
    const extensions = input.accept.split(',');
    const invalid = files.some(file => !extensions.some(ext => file.name.toLowerCase().endsWith(ext)));
    const message = invalid ? ui('invalidFiles') : '';
    input.setCustomValidity(message);
    error.textContent = message; error.hidden = !message;
    $('[data-file-title]', zone).textContent = files.length > 1 ? `${files.length} ${ui('selectedFiles')}` : files[0]?.name || ui('selectFiles');
    $('[data-file-description]', zone).textContent = files.length ? `${(files.reduce((n, file) => n + file.size, 0) / 1024 / 1024).toFixed(1)} MB · ${ui('ready')}` : ui('dropFiles');
    zone.classList.toggle('selected', Boolean(files.length));
    list.replaceChildren(); list.hidden = !files.length;
    files.forEach((file, index) => {
      const row = document.createElement('li'), name = document.createElement('span'), remove = document.createElement('button');
      name.textContent = file.name;
      remove.type = 'button'; remove.className = 'text-button'; remove.textContent = ui('remove');
      remove.setAttribute('aria-label', `${ui('remove')} ${file.name}`);
      remove.addEventListener('click', () => {
        files.splice(index, 1); update();
        input.dispatchEvent(new Event('input', { bubbles: true }));
        ($$('button', list)[Math.min(index, files.length - 1)] || input).focus();
      });
      row.append(name, remove); list.append(row);
    });
    const sas94Mode = platform?.value === 'sas94';
    $$('[data-sas94-control]').forEach(control => { control.disabled = !sas94Mode; });
  };
  const select = incoming => {
    if (!incoming.length) return;
    files = input.multiple ? [...files, ...incoming] : incoming;
    update();
  };
  input.addEventListener('change', () => select([...input.files]));
  input.addEventListener('collectionmodechange', update);
  ['dragenter', 'dragover'].forEach(name => zone.addEventListener(name, event => { event.preventDefault(); zone.classList.add('dragging'); }));
  ['dragleave', 'drop'].forEach(name => zone.addEventListener(name, event => { event.preventDefault(); zone.classList.remove('dragging'); }));
  zone.addEventListener('drop', event => {
    if (!event.dataTransfer.files.length) return;
    select([...event.dataTransfer.files]);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  update();
});

$$('[data-logo-picker]').forEach(picker => {
  const input = $('input[type=file]', picker), browse = $('[data-logo-browse]', picker);
  const name = $('[data-logo-name]', picker), remove = $('[data-logo-remove]', picker);
  const update = () => {
    const file = input.files[0];
    name.textContent = file?.name || ui('no_file_selected');
    remove.hidden = !file;
    picker.classList.toggle('selected', Boolean(file));
  };
  browse.addEventListener('click', () => input.click());
  input.addEventListener('change', update);
  remove.addEventListener('click', () => { input.value = ''; update(); input.dispatchEvent(new Event('input', { bubbles: true })); });
  ['dragenter', 'dragover'].forEach(eventName => picker.addEventListener(eventName, event => { event.preventDefault(); picker.classList.add('dragging'); }));
  ['dragleave', 'drop'].forEach(eventName => picker.addEventListener(eventName, event => { event.preventDefault(); picker.classList.remove('dragging'); }));
  picker.addEventListener('drop', event => { if (!event.dataTransfer.files.length) return; const transfer = new DataTransfer(); transfer.items.add(event.dataTransfer.files[0]); input.files = transfer.files; update(); });
  update();
});

let dirty = false;
$$('[data-dirty-form]').forEach(form => {
  function changed() { dirty = true; const label = $('[data-dirty-status]', form); if (label) label.textContent = ui('unsaved'); }
  form.addEventListener('input', changed); form.addEventListener('change', changed);
  form.addEventListener('submit', () => { dirty = false; });
});
window.addEventListener('beforeunload', event => { if (dirty) { event.preventDefault(); event.returnValue = ''; } });

const upload = $('[data-upload-form]');
if (upload) {
  const uploadButton = $('button[type=submit]', upload), archiveInput = upload.querySelector('input[name="archive"]');
  const updateUploadButton = () => { if (uploadButton && archiveInput) uploadButton.disabled = archiveInput.files.length === 0; };
  archiveInput?.addEventListener('change', updateUploadButton); archiveInput?.addEventListener('input', updateUploadButton); updateUploadButton();
  upload.addEventListener('submit', event => {
  event.preventDefault();
  const button = uploadButton, error = $('[data-form-error]', upload), progress = $('[data-upload-progress]', upload);
  error.hidden = true; if (progress) progress.hidden = false; button.disabled = true;
  const request = new XMLHttpRequest(); request.open('POST', upload.action);
  request.upload.addEventListener('progress', event => {
    if (event.lengthComputable) { const percent = Math.round(event.loaded / event.total * 100); if (progress) { const meter = $('progress', progress), label = $('span', progress); if (meter) meter.value = percent; if (label) label.textContent = percent < 100 ? `${ui('uploading')} ${percent}%` : ui('uploaded'); } }
  });
  const fail = message => { dirty = true; error.textContent = message; error.hidden = false; if (progress) progress.hidden = true; button.disabled = false; error.tabIndex = -1; error.focus(); };
  request.onload = () => {
    if (request.status >= 200 && request.status < 300) { dirty = false; window.location.assign(request.responseURL); }
    else {
      let message;
      try { message = JSON.parse(request.responseText).detail; } catch (_) { const parsed = new DOMParser().parseFromString(request.responseText, 'text/html'); message = $('[data-error-message]', parsed)?.textContent; }
      fail(typeof message === 'string' ? message : ui('uploadFailed'));
    }
  };
  request.onerror = () => fail(ui('interrupted'));
  request.send(new FormData(upload));
  });
}
$$('[data-other-select]').forEach(select => {
  const custom = select.parentElement?.querySelector('[data-other-custom]');
  const updateOther = () => { if (!custom) return; const active = select.value === '__other__'; custom.hidden = !active; custom.disabled = !active; custom.required = active; };
  select.addEventListener('change', updateOther); updateOther();
});

const search = $('[data-field-search]');
if (search) search.addEventListener('input', () => {
  const query = search.value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-PT');
  $$('[data-field-group]').forEach(group => {
    let matches = 0;
    $$('[data-question]', group).forEach(field => { const text = field.dataset.searchText.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-PT'); const match = text.includes(query); field.hidden = !match; if (match) matches++; });
    group.hidden = matches === 0;
    if (query && matches) group.open = true;
  });
});

$$('[data-depends-key]').forEach(control => {
  const key = control.dataset.dependsKey;
  if (!key) return;
  const dependencyQuestion = document.querySelector(`[data-field-key="${CSS.escape(key)}"]`);
  const dependency = document.querySelector(`[name="${CSS.escape(key)}"]`)
    || dependencyQuestion?.querySelector('input, select, textarea')
    || dependencyQuestion;
  const question = control.closest('[data-question], [data-viya-question]');
  const current = () => dependency?.value ?? dependency?.dataset.fieldValue ?? '';
  const update = () => {
    if (!question) return;
    const actual = current().trim().toLowerCase();
    const expected = control.dataset.dependsValue.trim().toLowerCase();
    const visible = expected === 'yes' ? ['yes', 'sim', 'true', '1'].includes(actual) : actual === expected;
    question.hidden = false;
    question.classList.toggle('portal-dependent-disabled', !visible);
    if (dependency) $$('input, select, textarea', question).forEach(item => { item.disabled = !visible; });
  };
  dependency?.addEventListener('change', update); dependency?.addEventListener('input', update); update();
});

// Keep validation feedback beside each answer while retaining native browser
// controls and the server-side validation gate.
$$('[data-question] input, [data-question] select, [data-question] textarea').forEach(control => {
  const message = control.closest('[data-question]')?.querySelector('.field-validation');
  if (!message) return;
  const updateValidation = () => {
    if (control.validity.valid) { message.hidden = true; message.textContent = ''; return; }
    const text = control.validity.valueMissing ? ui('required')
      : control.type === 'url' ? ui('url')
      : control.pattern ? ui('hostname')
      : control.type === 'date' ? ui('date')
      : control.type === 'number' ? ui('number')
      : ui('check');
    message.textContent = text; message.hidden = false;
  };
  control.addEventListener('invalid', updateValidation);
  control.addEventListener('input', updateValidation);
  control.addEventListener('change', updateValidation);
});

$$('[data-confirm]').forEach(form => form.addEventListener('submit', event => {
  if (!window.confirm(form.dataset.confirm)) event.preventDefault();
}));

const reapply = $('[data-confirm-reapply]');
if (reapply) reapply.addEventListener('click', () => {
  const fields = $('[data-conflict-fieldset]');
  if (!fields) return;
  fields.disabled = false; dirty = true; reapply.disabled = true;
  reapply.textContent = ui('prepared');
  $('input:not([type=hidden]),textarea,select', fields)?.focus();
});

const polling = $('[data-poll]');
if (polling) {
  const elapsed = $('[data-elapsed]', polling);
  let delay = 1500;
  async function poll() {
    try {
      const response = await fetch(polling.dataset.poll, { cache: 'no-store', headers: { 'Accept': 'application/json' } });
      if (response.status === 401 || response.status === 403) { $('[data-poll-message]', polling).textContent = ui('sessionEnded'); return; }
      if (!response.ok) throw new Error('status');
      const result = await response.json();
      if (['ready', 'error'].includes(result.state)) {
        if (!dirty) { window.location.reload(); return; }
        if (elapsed) elapsed.hidden = true;
        $('[data-processing-title]', polling).textContent = result.state === 'error' ? ui('processingAttention') : ui('processingComplete');
        $('[data-poll-message]', polling).textContent = result.error || ui('saveBeforeUpdate');
        return;
      }
      $('[data-processing-title]', polling).textContent = result.stage_label;
      if (elapsed) {
        elapsed.hidden = result.elapsed == null;
        const elapsedText = $('span', elapsed);
        if (elapsedText) elapsedText.textContent = result.elapsed || '';
      }
      $('[data-poll-message]', polling).textContent = '';
      delay = 1500;
    } catch (_) { $('[data-poll-message]', polling).textContent = ui('temporary'); delay = Math.min(delay * 2, 10000); }
    setTimeout(poll, delay);
  }
  setTimeout(poll, 1000);
}

const rowTable = $('[data-row-table]'), rowHost = $('[data-row-host]');
if (rowTable && rowHost) {
  const updateRowScope = () => { const global = rowTable.selectedOptions[0]?.dataset.scope === 'global'; rowHost.disabled = global; if (global) rowHost.value = ''; };
  rowTable.addEventListener('change', updateRowScope); updateRowScope();
}

// Repeated Viya questionnaire tables keep the exact document column order.
$$('[data-repeatable]').forEach(table => {
  const add = $('[data-add-repeatable]', table);
  const body = $('tbody', table);
  if (!add || !body) return;
  table.addEventListener('click', event => {
    const remove = event.target.closest('[data-remove-repeatable]');
    if (remove && body.rows.length > 1) remove.closest('tr').remove();
  });
  add.addEventListener('click', () => {
    const columns = (table.dataset.columns || '').split('|').filter(Boolean);
    const key = table.dataset.repeatable;
    const index = body.rows.length;
    const row = document.createElement('tr');
    columns.forEach((_, column) => {
      const cell = document.createElement('td');
      if (table.classList.contains('settings-contacts')) {
        if (column === 1) {
          const select = document.createElement('select'); select.name = 'contact_role';
          select.innerHTML = `<option value="">${ui('selectOption') || ''}</option>` + ['SAS Architect','SAS Administrator','Platform Administrator','Technical Lead'].map((role, index) => `<option value="${role}">${[ui('sasArchitect'),ui('sasAdministrator'),ui('platformAdministrator'),ui('technicalLead')][index]}</option>`).join('') + `<option value="__other__">${ui('otherSpecify') || 'Other (specify)...'}</option>`;
          cell.append(select);
        } else {
          const input = document.createElement('input'); input.name = 'contact_name'; cell.appendChild(input);
        }
      } else if (table.dataset.kind === 'personnel' && column === 1) {
        const select = document.createElement('select'); select.name = `${key}__${column}`; select.dataset.roleSelect = '';
        select.innerHTML = `<option value="">${ui('selectOption') || ''}</option>` + ['SAS Architect','SAS Administrator','Platform Administrator','Kubernetes Administrator','DevOps Engineer','Project Manager','Technical Lead','Security Engineer','Support Engineer'].map(role => `<option value="${role}">${role}</option>`).join('') + `<option value="__other__">${ui('otherSpecify') || 'Other (specify)...'}</option>`;
        const custom = document.createElement('input'); custom.name = `${key}__${column}__custom`; custom.dataset.roleCustom = ''; custom.placeholder = ui('customRole') || 'Enter custom role'; custom.hidden = true;
        cell.append(select, custom);
      } else if (table.dataset.kind === 'support_cases' && column === 2) {
        const input = document.createElement('textarea'); input.name = `${key}__${column}`; input.rows = 2; cell.appendChild(input);
      } else {
        const input = document.createElement('input'); input.name = `${key}__${column}`; cell.appendChild(input);
      }
      row.appendChild(cell);
    });
    body.appendChild(row);
    row.querySelector('input')?.focus();
  });
});

$$('[data-dirty-form]').forEach(form => form.addEventListener('submit', () => {
  $$('[data-role-select]', form).forEach(select => {
    if (select.value === '__other__') { const custom = select.parentElement?.querySelector('[data-role-custom]'); select.value = custom?.value.trim() || ''; }
  });
}));

$$('[data-role-select]').forEach(select => {
  const custom = select.parentElement?.querySelector('[data-role-custom]');
  const update = () => { if (!custom) return; const other = select.value === '__other__'; custom.hidden = !other; custom.disabled = !other; if (other) custom.name = `${select.name}__custom`; else { custom.removeAttribute('name'); custom.value = ''; } };
  select.addEventListener('change', update); update();
});
