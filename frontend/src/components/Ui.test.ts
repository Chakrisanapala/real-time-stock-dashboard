import { describe, expect, it } from 'vitest';
import { fmtMoney } from './Ui';

describe('fmtMoney', () => {
  it('formats USD and INR currencies properly', () => {
    expect(fmtMoney(1234.56, 'USD')).toBe('$1,234.56');
    expect(fmtMoney(2500, 'INR')).toBe('₹2,500.00');
    expect(fmtMoney(-42.5, 'USD')).toBe('-$42.50');
    expect(fmtMoney(null)).toBe('N/A');
  });
});
