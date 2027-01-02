'use strict';
(function () {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const locale = () => document.documentElement.lang === 'pt' ? 'pt-PT' : 'en-IE';
  const number = value => Math.round(value).toLocaleString(locale());
  const euro = value => `EUR ${Math.round(value).toLocaleString(locale())}`;
  const defaults = { consultants: 50, installationsPerConsultantPerYear: 5, sharedInstallationOverlapPct: 0, manualHoursPerInstallation: 24, automatedHumanHoursPerInstallation: 6, unattendedProcessingMinutes: 15, adoptionPct: 75, internalHourlyCostEur: 95, billableHourlyRateEur: 175, billableConversionPct: 35, initialDevelopmentInvestmentEur: 15000, annualMaintenanceHours: 80, annualInfrastructureCostEur: 1800, scaleSupportPer100Consultants: false };
  const presets = { conservative: { manualHoursPerInstallation: 16, automatedHumanHoursPerInstallation: 8, adoptionPct: 50, billableConversionPct: 20, sharedInstallationOverlapPct: 10, annualMaintenanceHours: 120 }, expected: { manualHoursPerInstallation: 24, automatedHumanHoursPerInstallation: 6, adoptionPct: 75, billableConversionPct: 35, sharedInstallationOverlapPct: 0, annualMaintenanceHours: 80 }, optimistic: { manualHoursPerInstallation: 30, automatedHumanHoursPerInstallation: 5, adoptionPct: 90, billableConversionPct: 50, sharedInstallationOverlapPct: 0, annualMaintenanceHours: 60 } };
  function clamp(value, min, max) { return Number.isFinite(value) ? Math.min(max, Math.max(min, value)) : min; }
  function calculate(input) {
    const t = {...defaults, ...input}; t.consultants = Math.round(clamp(Number(t.consultants), 1, 1000));
    ['installationsPerConsultantPerYear','sharedInstallationOverlapPct','manualHoursPerInstallation','automatedHumanHoursPerInstallation','unattendedProcessingMinutes','adoptionPct','internalHourlyCostEur','billableHourlyRateEur','billableConversionPct','initialDevelopmentInvestmentEur','annualMaintenanceHours','annualInfrastructureCostEur'].forEach(key => { t[key] = Number(t[key]) || 0; });
    const hoursSavedPerInstallation = Math.max(0, t.manualHoursPerInstallation - t.automatedHumanHoursPerInstallation); const uniqueAnnualInstallations = t.consultants * t.installationsPerConsultantPerYear * (1 - t.sharedInstallationOverlapPct / 100); const adoptedAnnualInstallations = uniqueAnnualInstallations * (t.adoptionPct / 100); const annualHoursRecovered = adoptedAnnualInstallations * hoursSavedPerInstallation; const grossRecoveredCapacityValueEur = annualHoursRecovered * t.internalHourlyCostEur; const multiplier = t.scaleSupportPer100Consultants ? Math.max(1, Math.ceil(t.consultants / 100)) : 1; const annualRecurringCostsEur = t.annualMaintenanceHours * t.internalHourlyCostEur * multiplier + t.annualInfrastructureCostEur * multiplier; const netAnnualEconomicValueEur = grossRecoveredCapacityValueEur - annualRecurringCostsEur; const potentialAdditionalBillableRevenueEur = annualHoursRecovered * (t.billableConversionPct / 100) * t.billableHourlyRateEur; const year1Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur; const year3Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur * 3; const year5Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur * 5; const paybackYears = t.initialDevelopmentInvestmentEur === 0 ? 0 : netAnnualEconomicValueEur > 0 ? t.initialDevelopmentInvestmentEur / netAnnualEconomicValueEur : null;
    return {inputs:t, annualHoursRecovered, annualFteEquivalent: annualHoursRecovered / 1760, potentialAdditionalBillableRevenueEur, paybackMonths: paybackYears === null ? null : paybackYears * 12, year1NetValue: grossRecoveredCapacityValueEur - year1Costs, threeYearNetEconomicValue: grossRecoveredCapacityValueEur * 3 - year3Costs, fiveYearNetEconomicValue: grossRecoveredCapacityValueEur * 5 - year5Costs};
  }
  function setupWorkflow(visual) { if (!visual) return; const explanation = $('[data-workflow-explanation]', visual); const stageLabel = $('[data-workflow-stage-label]', visual); const activate = stage => { const button = $(`[data-workflow-step=\"${stage}\"]`, visual); $$('[data-workflow-step]', visual).forEach(item => item.classList.toggle('is-active', item === button)); $$('[data-workflow-zone]', visual).forEach(zone => zone.classList.toggle('is-active', zone.dataset.workflowZone === stage || (stage === '2' && ['1','3'].includes(zone.dataset.workflowZone)) || (stage === '3' && zone.dataset.workflowZone === '3'))); visual.dataset.activeStage = stage; if (explanation) explanation.textContent = explanation.dataset[`stage${stage}`] || explanation.textContent; if (stageLabel) stageLabel.textContent = stageLabel.dataset[`stage${stage}`] || stageLabel.textContent; }; $$('[data-workflow-step]', visual).forEach(button => button.addEventListener('click', () => activate(button.dataset.workflowStep))); $$('[data-workflow-zone]', visual).forEach(zone => { zone.addEventListener('click', () => activate(zone.dataset.workflowZone)); zone.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); activate(zone.dataset.workflowZone); } }); }); activate(visual.dataset.activeStage || '1'); }
  function setupROI(root) {
    const state = {...defaults};
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const frames = new WeakMap();
    const formatters = {
      hoursRecovered: value => `${number(value)} h`, fteEquivalent: value => value.toFixed(2),
      netValue: value => euro(value), payback: value => value === null ? 'N/A' : `${value.toFixed(1)} ${document.documentElement.lang === 'pt' ? 'meses' : 'months'}`,
      manualHours: value => `${number(value)} h`, automatedHours: value => `${number(value)} h`, year3: value => euro(value), year5: value => euro(value), billableRevenue: value => euro(value)
    };
    function animateOutput(node, target, key) {
      const previous = Number(node.dataset.roiNumber);
      const start = Number.isFinite(previous) ? previous : target;
      const oldFrame = frames.get(node); if (oldFrame) cancelAnimationFrame(oldFrame);
      node.dataset.roiNumber = String(target);
      if (reduced || !Number.isFinite(previous) || Math.abs(target - start) < 0.001) { node.textContent = formatters[key](target); return; }
      const started = performance.now();
      const step = now => { const progress = Math.min(1, (now - started) / 200); const eased = 1 - (1 - progress) ** 3; node.textContent = formatters[key](start + (target - start) * eased); if (progress < 1) frames.set(node, requestAnimationFrame(step)); else frames.delete(node); };
      frames.set(node, requestAnimationFrame(step));
    }
    const setInputs = () => $$('[data-roi-input]', root).forEach(input => { if (input.dataset.roiInput in state) input.value = state[input.dataset.roiInput]; });
    const render = () => {
      const result = calculate(state);
      const outputs = {hoursRecovered: result.annualHoursRecovered, fteEquivalent: result.annualFteEquivalent, netValue: result.year1NetValue, payback: result.paybackMonths, manualHours: result.inputs.manualHoursPerInstallation, automatedHours: result.inputs.automatedHumanHoursPerInstallation, year3: result.threeYearNetEconomicValue, year5: result.fiveYearNetEconomicValue, billableRevenue: result.potentialAdditionalBillableRevenueEur};
      Object.entries(outputs).forEach(([key, value]) => { const node = $(`[data-roi-output="${key}"]`, root); if (node) animateOutput(node, value, key); });
      const scales = [['one_consultant',1],['one_team',10],['one_country',50],['one_region',200],['worldwide',1000]];
      const matrix = $('[data-roi-matrix]', root); if (!matrix) return; matrix.replaceChildren();
      const maxHours = Math.max(1, calculate({...state, consultants: 1000}).annualHoursRecovered);
      const labels = document.documentElement.lang === 'pt' ? {one_consultant:'1 Consultor',one_team:'1 Equipa (10)',one_country:'1 País (50)',one_region:'1 Região (200)',worldwide:'Global (1.000)'} : {one_consultant:'1 Consultant',one_team:'1 Team (10)',one_country:'1 Country (50)',one_region:'1 Region (200)',worldwide:'Worldwide (1,000)'};
      scales.forEach(([label, consultants]) => { const r = calculate({...state, consultants}); const tr = document.createElement('tr'); const scale = document.createElement('th'); scale.textContent = labels[label]; const hours = document.createElement('td'); hours.textContent = `${number(r.annualHoursRecovered)} h`; const value = document.createElement('td'); value.textContent = euro(r.year1NetValue); const bar = document.createElement('td'); const meter = document.createElement('progress'); meter.className='roi-bar'; meter.max=100; meter.setAttribute('aria-hidden','true'); const pct = Math.log10(r.annualHoursRecovered + 1) / Math.log10(maxHours + 1) * 100; meter.value=Math.max(0, Math.min(100, pct)); bar.append(meter); tr.append(scale,hours,value,bar); matrix.append(tr); });
    };
    $$('[data-roi-input]', root).forEach(input => input.addEventListener('input', () => { const key=input.dataset.roiInput; state[key] = Number(input.value); if (key === 'consultants') $$('[data-roi-input="consultants"]',root).forEach(peer => { peer.value=input.value; }); render(); }));
    $$('[data-roi-preset]', root).forEach(button => button.addEventListener('click', () => { Object.assign(state, defaults, presets[button.dataset.roiPreset]); $$('[data-roi-preset]',root).forEach(item=>item.classList.toggle('is-active',item===button)); setInputs(); render(); }));
    $('[data-roi-reset]', root)?.addEventListener('click', () => { Object.assign(state, defaults, presets.expected); $$('[data-roi-preset]',root).forEach(item=>item.classList.toggle('is-active', item.dataset.roiPreset === 'expected')); setInputs(); render(); });
    $('[data-roi-export]', root)?.addEventListener('click', () => { const r=calculate(state); const rows=[['Metric','Value'],['Consultants',r.inputs.consultants],['Hours recovered',r.annualHoursRecovered],['FTE equivalent',r.annualFteEquivalent],['Year 1 net value',r.year1NetValue],['Potential billable revenue',r.potentialAdditionalBillableRevenueEur]]; const blob=new Blob([rows.map(row=>row.map(value => `"${String(value).replaceAll('"','""')}"`).join(',')).join('\n')],{type:'text/csv'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='sasone-business-case.csv'; a.click(); URL.revokeObjectURL(a.href); });
    setInputs(); render();
  }
  function setupMapNavigation(svg, controls) {
    const {width, height} = svg.viewBox.baseVal;
    let box = [0, 0, width, height];
    let zoom = 1, frame = 0, drag = null;

    function draw(next) {
      box = next;
      svg.setAttribute('viewBox', box.join(' '));
    }
    function bounded(x, y, w, h) {
      return [clamp(x, 0, width - w), clamp(y, 0, height - h), w, h];
    }
    function changeZoom(action) {
      cancelAnimationFrame(frame);
      zoom = action === 'reset' ? 1 : clamp(zoom * (action === 'in' ? 2 : 0.5), 1, 8);
      const start = box;
      const w = width / zoom, h = height / zoom;
      const target = bounded(start[0] + (start[2] - w) / 2, start[1] + (start[3] - h) / 2, w, h);
      svg.classList.toggle('is-zoomed', zoom > 1);
      controls.forEach(button => {
        button.disabled = button.dataset.mapZoom === 'in' ? zoom === 8 : zoom === 1;
      });
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) { draw(target); return; }
      const begin = performance.now();
      function animate(now) {
        const t = 1 - (1 - clamp((now - begin) / 180, 0, 1)) ** 3;
        draw(start.map((value, i) => value + t * (target[i] - value)));
        if (t < 1) frame = requestAnimationFrame(animate);
      }
      frame = requestAnimationFrame(animate);
    }
    controls.forEach(button => button.addEventListener('click', () => changeZoom(button.dataset.mapZoom)));
    svg.addEventListener('dblclick', () => changeZoom('reset'));
    svg.addEventListener('keydown', event => {
      const action = ({'+':'in', '=':'in', '-':'out', Home:'reset'})[event.key];
      const delta = ({ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]})[event.key];
      if (action) changeZoom(action);
      else if (delta && zoom > 1) {
        cancelAnimationFrame(frame);
        draw(bounded(box[0] + delta[0]*box[2]/8, box[1] + delta[1]*box[3]/8, box[2], box[3]));
      } else return;
      event.preventDefault();
    });
    let suppressClick = false;
    svg.addEventListener('pointerdown', event => {
      suppressClick = false;
      if (zoom === 1 || event.button !== 0 || !event.isPrimary) return;
      cancelAnimationFrame(frame);
      drag = {x:event.clientX, y:event.clientY, box, scale:svg.getScreenCTM().a, id:event.pointerId};
    });
    svg.addEventListener('pointermove', event => {
      if (!drag || drag.id !== event.pointerId) return;
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (!suppressClick && Math.hypot(dx, dy) < 4) return;
      svg.setPointerCapture(event.pointerId);
      suppressClick = true;
      draw(bounded(drag.box[0] - dx/drag.scale, drag.box[1] - dy/drag.scale, drag.box[2], drag.box[3]));
    });
    ['pointerup','pointercancel','lostpointercapture'].forEach(type => svg.addEventListener(type, () => { drag = null; }));
    svg.addEventListener('pointerleave', () => { if (!suppressClick) drag = null; });
    svg.addEventListener('click', event => { if (suppressClick) event.stopPropagation(); }, true);
    controls.forEach(button => { button.disabled = button.dataset.mapZoom !== 'in'; });
  }

  function setupAdoption(root) {
    const svg = $('.world-map', root), list = $('.country-list', root);
    const pins = $('.map-active-pins', svg), tooltip = $('.map-tooltip', root);
    const rows = new Map(), countries = new Map(), names = new Map();
    const pt = locale() === 'pt-PT';
    const regions = typeof Intl.DisplayNames === 'function' && new Intl.DisplayNames([locale()], {type:'region'});
    const data = {network:JSON.parse(root.dataset.networkCountries), team:JSON.parse(root.dataset.teamCountries)};
    let selected;
    function name(code) { return names.get(code) || (regions && regions.of(code)) || code; }
    function label(code) { return name(code) + ' (' + code + ')'; }
    function describe(code) {
      const logins = data.network[code] || 0, members = data.team[code] || 0;
      const loginUnit = pt ? ['acesso','acessos'] : ['login','logins'];
      const teamUnit = pt ? ['membro da equipa','membros da equipa'] : ['team member','team members'];
      return [label(code), number(logins) + ' ' + loginUnit[Number(logins !== 1)],
              number(members) + ' ' + teamUnit[Number(members !== 1)]].join(' · ');
    }
    function highlight(code) {
      countries.get(selected)?.classList.remove('is-highlighted');
      rows.get(selected)?.classList.remove('is-highlighted');
      selected = code;
      tooltip.hidden = !code;
      if (!code) return;
      countries.get(code)?.classList.add('is-highlighted');
      rows.get(code)?.classList.add('is-highlighted');
      tooltip.textContent = describe(code);
    }
    $$('.map-country', svg).forEach(country => {
      const code = country.dataset.country;
      countries.set(code, country);
      names.set(code, (regions && regions.of(code)) || (pt ? country.dataset.namePt : country.getAttribute('aria-label')));
      country.setAttribute('aria-label', describe(code));
    });
    function render(mode) {
      highlight(null);
      rows.clear();
      list.replaceChildren();
      pins.replaceChildren();
      countries.forEach(country => country.removeAttribute('data-tier'));
      $$('[data-map-mode]', root).forEach(button => {
        const active = button.dataset.mapMode === mode;
        button.classList.toggle('is-active', active);
        button.setAttribute('aria-pressed', String(active));
      });
      const entries = Object.entries(data[mode]).filter(([code, count]) => /^[A-Z]{2}$/.test(code) && count > 0)
        .sort(([a, x], [b, y]) => y - x || name(a).localeCompare(name(b), locale()));
      const max = entries[0]?.[1];
      for (const [code, count] of entries) {
        const country = countries.get(code);
        if (country) {
          const ratio = count / max;
          country.dataset.tier = String(1 + [0.2, 0.4, 0.7].filter(limit => ratio > limit).length);
          const pin = document.createElementNS(svg.namespaceURI, 'circle');
          pin.setAttribute('cx', country.dataset.cx);
          pin.setAttribute('cy', country.dataset.cy);
          pin.setAttribute('r', '2.7');
          pins.append(pin);
        }
        const item = document.createElement('li'), button = document.createElement('button');
        const title = document.createElement('span'), value = document.createElement('strong');
        const bar = document.createElement('progress');
        button.type = 'button';
        button.dataset.code = code;
        title.textContent = label(code);
        value.textContent = number(count);
        bar.className = 'country-bar';
        bar.max = max;
        bar.value = count;
        bar.setAttribute('aria-hidden', 'true');
        button.append(title, value, bar);
        item.append(button);
        list.append(item);
        rows.set(code, button);
      }
      $('[data-map-empty]', root).hidden = entries.length > 0;
      const unknown = $('.map-unattributed', root);
      unknown.hidden = !(data[mode].UNKNOWN > 0);
      $('span', unknown).textContent = number(data[mode].UNKNOWN || 0);
    }
    function identify(event) {
      const node = event.target.closest('[data-country], [data-code]');
      if (node) highlight(node.dataset.country || node.dataset.code);
    }
    for (const target of [svg, list]) {
      ['pointerover','focusin','click'].forEach(type => target.addEventListener(type, identify));
      target.addEventListener('pointerleave', () => highlight(null));
      target.addEventListener('focusout', () => highlight(null));
    }
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape') highlight(null);
      if (event.target.matches('.map-country') && ['Enter',' '].includes(event.key)) {
        event.preventDefault();
        identify(event);
      }
    });
    $$('[data-map-mode]', root).forEach(button => button.addEventListener('click', () => render(button.dataset.mapMode)));
    setupMapNavigation(svg, $$('[data-map-zoom]', root));
    render('network');
  }
  $$('.world-access').forEach(setupAdoption);
  $$('[data-business-tab]').forEach(button => button.addEventListener('click', () => { const target=button.dataset.businessTab; $$('[data-business-tab]').forEach(item=>{item.classList.toggle('is-active',item===button);item.setAttribute('aria-selected',String(item===button));}); $$('[data-business-panel]').forEach(panel=>panel.hidden=panel.dataset.businessPanel!==target); }));
  $$('[data-workflow-visual]').forEach(setupWorkflow); $$('[data-business-panel="roi"]').forEach(setupROI);
})();
