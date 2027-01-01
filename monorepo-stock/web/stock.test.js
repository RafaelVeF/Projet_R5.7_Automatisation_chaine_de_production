import test from 'node:test'
import assert from 'node:assert/strict'
import { payload, validate } from './src/stock.js'
const base = { mode: 'manual', format: 'EAN13', code: '0001234567895', operation: 'consultation' }
test('zéros et absence de quantité', () => {
  assert.equal(validate(base), '')
  assert.equal(payload(base).get('code'), base.code)
  assert.equal(payload(base).has('quantite'), false)
})
test('conservation des espaces QR', () => {
  assert.equal(payload({...base, format: 'QR', code: 'A '}).get('code'), 'A ')
})
test('quantités positives', () => {
  for (const quantity of ['0', '1.2', '', '-1', '2147483648'])
    assert.ok(validate({...base, operation: 'sortie', quantity}))
  assert.equal(validate({...base, operation: 'entree', quantity: '3'}), '')
})
test('images et limite 5 Mo', () => {
  for (const size of [0, 5242881]) assert.ok(validate({...base, mode: 'image', file: {size, type: 'image/png'}}))
  assert.equal(validate({...base, mode: 'image', file: {size: 5242880, type: 'image/jpeg'}}), '')
})
