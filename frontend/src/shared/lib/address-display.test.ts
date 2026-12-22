import { expect, it } from 'vitest';
import { addressChoiceLabels, displayAddress, displayAddressLabel, displayAddressMentions } from './address-display';

it.each([
  ['7PG7XWWR+23 Xã Gia Lâm,Thành phố Hà Nội', 'Xã Gia Lâm, Thành phố Hà Nội'],
  ['Nhà văn hóa — 7PG7XWWR+23MJ, Xã Gia Lâm', 'Nhà văn hóa, Xã Gia Lâm'],
  ['Cổng (21.0356, 105.8321), Phường Cửa Nam', 'Cổng, Phường Cửa Nam'],
  ['105.8321, 21.0356', 'Vị trí đã ghim'],
  ['7PG7XWWR+', 'Vị trí đã ghim'],
  ['XWRW+CF7 — ghim phía đông', 'Vị trí đã ghim — ghim phía đông'],
  ['Cổng 2, số 12/3 Đường 3/2, Phường Cửa Nam', 'Cổng 2, số 12/3 Đường 3/2, Phường Cửa Nam'],
  ['C++ và 23+45', 'C++ và 23+45'],
])('shows readable address %s', (input, expected) => {
  expect(displayAddressLabel(input)).toBe(expected);
});

it('preserves the receipt wording and maintains distinct choices for legacy pins', () => {
  const a = { display_address: 'XWRW+CF7, Xã Gia Lâm', location: { lat: 21.04, lng: 105.86 } };
  const b = { display_address: 'XWRW+CH7, Xã Gia Lâm', location: { lat: 21.04, lng: 105.85 } };
  expect(addressChoiceLabels([a, b].map(item => ({ label: item.display_address })))).toEqual([
    'Xã Gia Lâm — Ghim 1', 'Xã Gia Lâm — Ghim 2',
  ]);
  expect(displayAddress(a, 'Chưa chọn')).toBe('Xã Gia Lâm');
  expect(a.display_address).toBe('XWRW+CF7, Xã Gia Lâm');
  expect(displayAddressMentions('Đón tại XWRW+CF7, Xã Gia Lâm, trả tại 21.0356,105.8321. Tổng cước là 70.100 đồng.'))
    .toBe('Đón tại Xã Gia Lâm, trả tại Vị trí đã ghim. Tổng cước là 70.100 đồng.');
  expect(displayAddressMentions('Bác đi từ XWRW+CF7 đến Cổng 2.')).toBe('Bác đi từ Vị trí đã ghim đến Cổng 2.');
});
