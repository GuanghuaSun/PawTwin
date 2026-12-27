// The public snapshot contains aggregates and a status for this session only.
const paths = {
  book: '<path d="M5 4h12a2 2 0 0 1 2 2v14H6a3 3 0 0 1-3-3V6a2 2 0 0 1 2-2Z"/><path d="M3 17a3 3 0 0 1 3-3h13M7 8h8m-8 3h5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  tick: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  refresh: '<path d="M20 6v6h-6M4 17a9 9 0 1 0-.5-8"/>',
  arrow: '<path d="m6 9 6 6 6-6"/>'
};
const icon = key => `<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24"
  fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"
  stroke-width="1.8">${paths[key]}</svg>`;
const amount = sen => `RM ${Math.floor(sen / 100)}.${String(sen % 100).padStart(2, '0')}`;

export function showTransparency(element, snapshot, lang, refresh) {
  const en = lang === 'en';
  const t = (zh, english) => en ? english : zh;
  const { month, report: r, pending, receipt } = snapshot;
  const expanded = element.querySelector('[data-details]')?.getAttribute('aria-expanded') === 'true';
  const focused = document.activeElement;
  const restore = element.contains(focused) && focused.closest('button');
  const count = n => t(`${n} 笔`, `${n} ${n === 1 ? 'order' : 'orders'}`);
  const recorded = n => n == null ? t('未记录', 'Not recorded') : String(n);
  const included = receipt === 'included' && r;
  const individual = receipt === 'none' ? '' : `
    <p data-receipt="${included ? 'included' : 'pending'}">
      ${icon(included ? 'tick' : 'clock')}
      ${included ? t('你的这笔模拟资助已计入本期月报', 'Your simulated order is in this report')
        : t('你的这笔模拟资助已确认，等待机构对账', 'Your simulated order is confirmed and awaiting reconciliation')}
    </p>`;
  const line = (label, value, sign = '') => `<div><dt>${label}</dt><dd>${sign}${amount(value)}</dd></div>`;
  const showGoal = r?.days != null && r.goal > 0;
  const coverage = showGoal ? Math.round(100 * r.days / r.goal) : null;
  const detail = !r ? `
    <p>${t('确认后，模拟订单先进入待核对列表。机构核对净额、用款和余额并展示月报后，这里才会显示汇总。供餐记录由机构另行填写。',
      'Confirmed orders await review. The shelter checks the net amount, spending and balance before sharing the monthly totals here. It enters feeding records separately.')}</p>`
    : `<section>
      <h3>${t('模拟资金去向', 'Simulated fund breakdown')}</h3>
      <dl>
        ${line(t('确认总额', 'Confirmed total'), r.gross)}
        ${line(t('假设手续费', 'Estimated fees'), r.fee, '− ')}
        ${line(t('模拟净额', 'Net funds'), r.net)}
        ${line(t('模拟用款', 'Spending'), r.paid, '− ')}
        ${line(t('模拟结余', 'Remaining balance'), r.balance)}
      </dl>
      <p>${t('手续费按每笔金额的 3% 加 RM 1.00 估算。仅汇总本期已核对的订单，待核对订单另计。',
        'Fees assume 3% plus RM 1.00 per order. These totals cover reconciled orders only. Pending orders are counted separately.')}</p>
    </section>
    <section>
      <h3>${t('模拟供餐记录', 'Simulated feeding log')}</h3>
      <dl>
        <div><dt>${t('本月供餐（动物日）', 'Animal-days fed this month')}</dt><dd>${recorded(r.days)}</dd></div>
        <div><dt>${t('月度目标（动物日）', 'Target in animal-days')}</dt><dd>${recorded(r.goal)}</dd></div>
        ${showGoal ? `<div class="pt-progress"><dt><progress max="${r.goal}" value="${Math.min(r.days,r.goal)}"
          aria-label="${t('供餐目标完成度', 'Feeding target reached')}"></progress></dt><dd>${coverage}%</dd></div>` : ''}
        <div><dt>${t('最近 28 天缺粮天数', 'Shortage days in the last 28 days')}</dt><dd>${recorded(r.short)}</dd></div>
      </dl>
      <p>${t('一只动物一天内得到供餐计 1 个动物日。缺粮天数记录因缺粮未按计划供餐的日子。两项均为独立填写的演练数据，无法证明资助带来的实际效果。',
        'One animal fed for one day counts once, even with multiple meals. Shortage days count missed feeding plans due to lack of food. These separate practice entries cannot establish real impact.')}</p>
    </section>`;

  element.lang = en ? 'en' : 'zh-CN';
  element.innerHTML = `
    <div class="pt-intro">
      <div>
        <p class="pt-period">${icon('book')}<span data-month></span> UTC · ${t('空间内模拟', 'Simulation')}</p>
        <h2>${t('模拟资助月报', 'Monthly support report')}</h2>
      </div>
      <button type="button" data-refresh>${icon('refresh')}${t('刷新', 'Refresh')}</button>
    </div>
    <div role="status">
      ${individual}
      <div class="pt-summary">
        ${r ? `<span data-report>${t(`第 ${r.number} 版 · 已核对 ${count(r.n)}`, `Version ${r.number} · ${count(r.n)} reconciled`)}</span>`
          : `<span>${t('本月暂无已展示的月报', 'No report shared this month')}</span>`}
        <span data-pending>${t(`待核对 ${count(pending)}`, `${count(pending)} pending`)}</span>
      </div>
      <p class="pt-notice">${t('不会扣款，真实到账 RM 0.00。', 'No charge. Real funds received RM 0.00.')}</p>
    </div>
    <button type="button" data-details aria-controls="pt-report-body">
      ${r ? t('资金明细与供餐记录', 'Fund breakdown and feeding log') : t('月报如何生成', 'How reports work')}${icon('arrow')}
    </button>
    <div id="pt-report-body">${detail}</div>
    <p role="alert" hidden></p>`;
  element.querySelector('[data-month]').textContent = month;
  const button = element.querySelector('[data-details]');
  const update = open => {
    button.setAttribute('aria-expanded', String(open));
    element.querySelector('#pt-report-body').hidden = !open;
  };
  update(expanded);
  button.onclick = () => update(button.getAttribute('aria-expanded') !== 'true');
  const reload = element.querySelector('[data-refresh]');
  reload.onclick = async () => {
    if (reload.hasAttribute('aria-busy')) return;
    reload.setAttribute('aria-busy', 'true');
    const warning = element.querySelector('[role=alert]');
    warning.hidden = true;
    try {
      await refresh();
    } catch {
      warning.hidden = false;
      warning.textContent = t('刷新失败，当前仍为上次的数据。请稍后重试。', 'Refresh failed. These are the last known figures. Please retry.');
    } finally {
      reload.removeAttribute('aria-busy');
    }
  };
  if (restore) (restore.hasAttribute('data-refresh') ? reload : button).focus({preventScroll: true});
}
