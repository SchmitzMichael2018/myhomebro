import React from 'react';

const money = cents => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);

export default function WebsiteQuoteCart({ items, selected, onChange, disabled }) {
  const chosen = items.filter(item => selected.includes(item.id));
  const total = key => chosen.reduce((sum, item) => sum + (item[key] ?? 0), 0);
  return (
    <fieldset className="wcd-wide wcd-quote-cart" disabled={disabled} data-testid="website-quote-cart">
      <legend>Website services</legend>
      <p>Sample estimates for review. Hosting and other provider fees are separate.</p>
      {items.map(item => (
        <label key={item.id}>
          <span>
            <input type="checkbox" checked={selected.includes(item.id)}
              onChange={event => onChange(event.target.checked
                ? [...selected, item.id] : selected.filter(id => id !== item.id))} />
            {item.name} · {item.one_time_cents == null ? 'Custom quote' : item.monthly_cents
              ? `${money(item.monthly_cents)}/month` : money(item.one_time_cents)}
          </span>
          <small>{item.scope}</small>
        </label>
      ))}
      <p aria-live="polite">
        Estimated one-time subtotal {money(total('one_time_cents'))}
        {' · '}Recurring services {money(total('monthly_cents'))}/month
        {chosen.some(item => item.one_time_cents == null) && ' · Custom services are quoted separately'}
      </p>
    </fieldset>
  );
}
