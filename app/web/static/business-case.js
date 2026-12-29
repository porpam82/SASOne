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
  function setupScanner(root) {
    const range = $('[data-scanner-range]', root); if (!range) return;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const set = value => { const pos = clamp(Number(value), 12, 88); root.style.setProperty('--scan-pos', `${pos}%`); range.value = pos; };
    let paused = reduced;
    ['mouseenter','focusin','pointerdown','keydown'].forEach(event => root.addEventListener(event, () => { paused = true; }));
    range.addEventListener('input', () => set(range.value)); set(50);
    if (!reduced) { let started = performance.now(); const sweep = now => { if (paused) return; const phase = ((now-started)/2600) % 2; set(35 + (phase <= 1 ? phase : 2-phase) * 30); requestAnimationFrame(sweep); }; requestAnimationFrame(sweep); }
  }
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
      scales.forEach(([label, consultants]) => { const r = calculate({...state, consultants}); const tr = document.createElement('tr'); const scale = document.createElement('th'); scale.textContent = labels[label]; const hours = document.createElement('td'); hours.textContent = `${number(r.annualHoursRecovered)} h`; const value = document.createElement('td'); value.textContent = euro(r.year1NetValue); const bar = document.createElement('td'); const meter = document.createElement('span'); meter.className='roi-bar'; const pct = Math.log10(r.annualHoursRecovered + 1) / Math.log10(maxHours + 1) * 100; meter.style.setProperty('--bar', `${Math.max(0, Math.min(100, pct))}%`); bar.append(meter); tr.append(scale,hours,value,bar); matrix.append(tr); });
    };
    $$('[data-roi-input]', root).forEach(input => input.addEventListener('input', () => { const key=input.dataset.roiInput; state[key] = Number(input.value); if (key === 'consultants') $$('[data-roi-input="consultants"]',root).forEach(peer => { peer.value=input.value; }); render(); }));
    $$('[data-roi-preset]', root).forEach(button => button.addEventListener('click', () => { Object.assign(state, defaults, presets[button.dataset.roiPreset]); $$('[data-roi-preset]',root).forEach(item=>item.classList.toggle('is-active',item===button)); setInputs(); render(); }));
    $('[data-roi-reset]', root)?.addEventListener('click', () => { Object.assign(state, defaults, presets.expected); $$('[data-roi-preset]',root).forEach(item=>item.classList.toggle('is-active', item.dataset.roiPreset === 'expected')); setInputs(); render(); });
    $('[data-roi-export]', root)?.addEventListener('click', () => { const r=calculate(state); const rows=[['Metric','Value'],['Consultants',r.inputs.consultants],['Hours recovered',r.annualHoursRecovered],['FTE equivalent',r.annualFteEquivalent],['Year 1 net value',r.year1NetValue],['Potential billable revenue',r.potentialAdditionalBillableRevenueEur]]; const blob=new Blob([rows.map(row=>row.map(value => `"${String(value).replaceAll('"','""')}"`).join(',')).join('\n')],{type:'text/csv'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='sasone-business-case.csv'; a.click(); URL.revokeObjectURL(a.href); });
    setInputs(); render();
  }
  $$('[data-business-tab]').forEach(button => button.addEventListener('click', () => { const target=button.dataset.businessTab; $$('[data-business-tab]').forEach(item=>{item.classList.toggle('is-active',item===button);item.setAttribute('aria-selected',String(item===button));}); $$('[data-business-panel]').forEach(panel=>panel.hidden=panel.dataset.businessPanel!==target); }));
  $$('[data-workflow-visual]').forEach(setupWorkflow); $$('[data-scanner]').forEach(setupScanner); $$('[data-business-panel="roi"]').forEach(setupROI);
})();
