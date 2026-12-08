import React from 'react';

const money = cents => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);

export default function WebsiteQuoteCart({
  items, selected, onChange, path, onPathChange, existingAnalytics, onAnalyticsChange,
  businessType, disabled,
}) {
  const standard = selected.includes('multi-page');
  const tracking = selected.includes('action-tracking');
  const trackingItem = items.find(item => item.id === 'action-tracking');
  const needsAnalytics = tracking && !standard && !existingAnalytics;
  const offered = items.filter(item => (!item.restaurant || !businessType || businessType === 'restaurant')
    && (!item.existing_only || path === 'improve'));
  const included = item => (standard && item.included_with_standard) || (tracking && item.id === 'analytics');
  const price = item => tracking && item.id === 'action-tracking' && (standard || existingAnalytics)
    ? item.upgrade_cents : item.one_time_cents;
  const chosen = offered.filter(item => selected.includes(item.id) && !included(item));
  const oneTime = chosen.filter(item => item.one_time_cents != null && item.one_time_cents > 0);
  const monthly = chosen.reduce((sum, item) => sum + (item.monthly_cents ?? 0), 0);
  const custom = chosen.some(item => item.one_time_cents == null);

  return (
    <fieldset className="wcd-wide wcd-quote-cart" disabled={disabled} data-testid="website-quote-cart">
      <legend>Request a quote</legend>
      <label>
        What would you like to do?
        <select value={path} onChange={event => onPathChange(event.target.value)}>
          <option value="build">Build a website</option>
          <option value="improve">Improve my existing site</option>
        </select>
      </label>
      <p>Choose one package with extras, or select standalone services. Domain, hosting, and other provider fees are separate.</p>
      {offered.map(item => {
        const bundled = included(item);
        const checked = selected.includes(item.id);
        const requiredAnalytics = needsAnalytics && item.id === 'analytics';
        const label = requiredAnalytics ? `${money(trackingItem.one_time_cents - trackingItem.upgrade_cents)} (required for tracking)`
          : bundled ? 'Included' : item.one_time_cents == null ? 'By quote'
          : item.monthly_cents ? `${money(item.monthly_cents)}/month`
            : `${item.price_kind === 'from' ? 'From ' : ''}${money(item.id === 'action-tracking' ? item.upgrade_cents : price(item))}`;
        return (
          <label key={item.id}>
            <span>
              <input type="checkbox" checked={bundled || checked} disabled={bundled}
                onChange={event => onChange(event.target.checked
                  ? [...selected.filter(id => !item.package || !items.find(row => row.id === id)?.package), item.id]
                  : selected.filter(id => id !== item.id))} />
              {item.name} — {label}
            </span>
            <small>{item.scope}{item.id === 'action-tracking' && ' Requires Basic Analytics.'}</small>
          </label>
        );
      })}
      {tracking && !standard && (
        <label>
          <input type="checkbox" checked={existingAnalytics} onChange={event => onAnalyticsChange(event.target.checked)} />
          Basic Analytics is already set up
        </label>
      )}
      <p aria-live="polite">
        {oneTime.length > 0 && <>Estimated one-time subtotal {oneTime.some(item => item.price_kind === 'from') && 'from '}
          {money(oneTime.reduce((sum, item) => sum + price(item), 0))} before tax. </>}
        Optional monthly services {money(monthly)}/month.
        {custom && ' Custom work is priced separately. Describe your needs in the website goals field.'}
      </p>
    </fieldset>
  );
}
