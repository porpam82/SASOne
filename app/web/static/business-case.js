'use strict';
(function () {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const euro = value => `EUR ${Math.round(value).toLocaleString('en-IE')}`;
  const defaults = {
    consultants: 50, installationsPerConsultantPerYear: 5, sharedInstallationOverlapPct: 0,
    manualHoursPerInstallation: 24, automatedHumanHoursPerInstallation: 6,
    unattendedProcessingMinutes: 15, adoptionPct: 75, internalHourlyCostEur: 95,
    billableHourlyRateEur: 175, billableConversionPct: 35,
    initialDevelopmentInvestmentEur: 15000, annualMaintenanceHours: 80,
    annualInfrastructureCostEur: 1800, scaleSupportPer100Consultants: false
  };
  const presets = {
    conservative: { manualHoursPerInstallation: 16, automatedHumanHoursPerInstallation: 8, adoptionPct: 50, billableConversionPct: 20, sharedInstallationOverlapPct: 10, annualMaintenanceHours: 120 },
    expected: { manualHoursPerInstallation: 24, automatedHumanHoursPerInstallation: 6, adoptionPct: 75, billableConversionPct: 35, sharedInstallationOverlapPct: 0, annualMaintenanceHours: 80 },
    optimistic: { manualHoursPerInstallation: 30, automatedHumanHoursPerInstallation: 5, adoptionPct: 90, billableConversionPct: 50, sharedInstallationOverlapPct: 0, annualMaintenanceHours: 60 }
  };
  function clamp(value, min, max) { return Number.isFinite(value) ? Math.min(max, Math.max(min, value)) : min; }
  function calculate(input) {
    const t = {...defaults, ...input};
    t.consultants = Math.round(clamp(Number(t.consultants), 0, 10000));
    ['installationsPerConsultantPerYear','sharedInstallationOverlapPct','manualHoursPerInstallation','automatedHumanHoursPerInstallation','unattendedProcessingMinutes','adoptionPct','internalHourlyCostEur','billableHourlyRateEur','billableConversionPct','initialDevelopmentInvestmentEur','annualMaintenanceHours','annualInfrastructureCostEur'].forEach(key => { t[key] = Number(t[key]) || 0; });
    const hoursSavedPerInstallation = Math.max(0, t.manualHoursPerInstallation - t.automatedHumanHoursPerInstallation);
    const rawAnnualInstallations = t.consultants * t.installationsPerConsultantPerYear;
    const uniqueAnnualInstallations = rawAnnualInstallations * (1 - t.sharedInstallationOverlapPct / 100);
    const adoptedAnnualInstallations = uniqueAnnualInstallations * (t.adoptionPct / 100);
    const annualHoursRecovered = adoptedAnnualInstallations * hoursSavedPerInstallation;
    const grossRecoveredCapacityValueEur = annualHoursRecovered * t.internalHourlyCostEur;
    const multiplier = t.scaleSupportPer100Consultants ? Math.max(1, Math.ceil(t.consultants / 100)) : 1;
    const annualRecurringCostsEur = t.annualMaintenanceHours * t.internalHourlyCostEur * multiplier + t.annualInfrastructureCostEur * multiplier;
    const netAnnualEconomicValueEur = grossRecoveredCapacityValueEur - annualRecurringCostsEur;
    const potentialAdditionalBillableHours = annualHoursRecovered * (t.billableConversionPct / 100);
    const potentialAdditionalBillableRevenueEur = potentialAdditionalBillableHours * t.billableHourlyRateEur;
    const year1Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur;
    const year3Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur * 3;
    const year5Costs = t.initialDevelopmentInvestmentEur + annualRecurringCostsEur * 5;
    const paybackYears = t.initialDevelopmentInvestmentEur === 0 ? 0 : netAnnualEconomicValueEur > 0 ? t.initialDevelopmentInvestmentEur / netAnnualEconomicValueEur : null;
    return {inputs:t, hoursSavedPerInstallation, annualHoursRecovered, annualFteEquivalent: annualHoursRecovered / 1760, grossRecoveredCapacityValueEur, netAnnualEconomicValueEur, potentialAdditionalBillableRevenueEur, paybackMonths: paybackYears === null ? null : paybackYears * 12, year1NetValue: grossRecoveredCapacityValueEur - year1Costs, threeYearNetEconomicValue: grossRecoveredCapacityValueEur * 3 - year3Costs, fiveYearNetEconomicValue: grossRecoveredCapacityValueEur * 5 - year5Costs};
  }
  function setupROI(root) {
    const state = {...defaults}; let preset = 'expected';
    const setInputs = () => $$('[data-roi-input]', root).forEach(input => { if (input.dataset.roiInput in state) input.value = state[input.dataset.roiInput]; });
    const render = () => {
      const result = calculate(state);
      const outputs = {hoursRecovered: result.annualHoursRecovered.toFixed(1), fteEquivalent: result.annualFteEquivalent.toFixed(2), netValue: euro(result.year1NetValue), payback: result.paybackMonths === null ? 'N/A' : `${result.paybackMonths.toFixed(1)} months`, manualHours: `${result.inputs.manualHoursPerInstallation.toFixed(1)} h`, automatedHours: `${result.inputs.automatedHumanHoursPerInstallation.toFixed(1)} h`, year3: euro(result.threeYearNetEconomicValue), year5: euro(result.fiveYearNetEconomicValue)};
      Object.entries(outputs).forEach(([key,value]) => { const node = $(`[data-roi-output="${key}"]`, root); if (node) node.textContent = value; });
      const scales = [['one_consultant',1],['one_team',10],['one_country',50],['one_region',200],['worldwide',1000]];
      const matrix = $('[data-roi-matrix]', root); matrix.replaceChildren();
      const labels = document.documentElement.lang === 'pt' ? {one_consultant:'1 Consultor',one_team:'1 Equipa (10)',one_country:'1 País (50)',one_region:'1 Região (200)',worldwide:'Global (1.000)'} : {one_consultant:'1 Consultant',one_team:'1 Team (10)',one_country:'1 Country (50)',one_region:'1 Region (200)',worldwide:'Worldwide (1,000)'};
      scales.forEach(([label, consultants]) => { const r = calculate({...state, consultants}); const tr = document.createElement('tr'); const scale = document.createElement('th'); scale.textContent = labels[label]; const hours = document.createElement('td'); hours.textContent = r.annualHoursRecovered.toFixed(1); const value = document.createElement('td'); value.textContent = euro(r.year1NetValue); const bar = document.createElement('td'); const meter = document.createElement('span'); meter.className='roi-bar'; meter.style.setProperty('--bar', `${Math.min(100, r.annualHoursRecovered / Math.max(1, result.annualHoursRecovered) * 100)}%`); bar.append(meter); tr.append(scale,hours,value,bar); matrix.append(tr); });
    };
    $$('[data-roi-input]', root).forEach(input => input.addEventListener('input', () => { const key=input.dataset.roiInput; state[key] = Number(input.value); if (key === 'consultants') $$('[data-roi-input="consultants"]',root).forEach(peer => { peer.value=input.value; }); render(); }));
    $$('[data-roi-preset]', root).forEach(button => button.addEventListener('click', () => { preset=button.dataset.roiPreset; Object.assign(state, defaults, presets[preset]); $$('[data-roi-preset]',root).forEach(item=>item.classList.toggle('is-active',item===button)); setInputs(); render(); }));
    $('[data-roi-reset]', root)?.addEventListener('click', () => { preset='expected'; Object.assign(state, defaults, presets.expected); setInputs(); render(); });
    $('[data-roi-export]', root)?.addEventListener('click', () => { const r=calculate(state); const rows=[['Metric','Value'],['Consultants',r.inputs.consultants],['Hours recovered',r.annualHoursRecovered],['FTE equivalent',r.annualFteEquivalent],['Year 1 net value',r.year1NetValue],['Potential billable revenue',r.potentialAdditionalBillableRevenueEur]]; const blob=new Blob([rows.map(row=>row.join(',')).join('\n')],{type:'text/csv'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='sasone-business-case.csv'; a.click(); URL.revokeObjectURL(a.href); });
    setInputs(); render();
  }
  function setupPreviews(root) {
    const platform = $('[data-preview-platform]',root), scenario = $('[data-scenario]',root);
    const names = {single:'SAS 9.4 Linux',grid:'SAS 9.4 Linux · Multi-Tier + Grid',viya:'SAS Viya 4'};
    scenario?.addEventListener('change', () => $$('.document-preview [data-preview-platform]',root).forEach(item => item.textContent=names[scenario.value]));
    $$('[data-page]',root).forEach(button => button.addEventListener('click', () => { $$('[data-page]',root).forEach(item=>{item.classList.toggle('is-active',item===button);item.setAttribute('aria-selected',String(item===button));}); $$('[data-preview-page]',root).forEach(page=>page.hidden=page.dataset.previewPage!==button.dataset.page); }));
    if (platform) platform.textContent=names[scenario?.value || 'single'];
  }
  $$('[data-business-tab]').forEach(button => button.addEventListener('click', () => { const target=button.dataset.businessTab; $$('[data-business-tab]').forEach(item=>{item.classList.toggle('is-active',item===button);item.setAttribute('aria-selected',String(item===button));}); $$('[data-business-panel]').forEach(panel=>panel.hidden=panel.dataset.businessPanel!==target); }));
  $$('[data-sample-preview]').forEach(setupPreviews);
  $$('[data-roi-input="consultants"]').forEach(() => {});
  $$('[data-business-panel="roi"]').forEach(setupROI);
})();
