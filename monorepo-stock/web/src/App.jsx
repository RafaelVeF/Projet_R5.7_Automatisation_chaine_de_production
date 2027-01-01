import { useState } from 'react'
import { messages, payload, validate } from './stock'

const initial = {
  mode: 'manual', format: 'EAN13', code: '', file: null,
  operation: 'consultation', quantity: '1',
}

const buttons = {
  consultation: 'Consulter le stock',
  entree: 'Confirmer l’entrée',
  sortie: 'Confirmer la sortie',
}

function Fiche({ result }) {
  const { fiche, operation } = result
  return (
    <section>
      <h2>Fiche produit</h2>
      {operation !== 'consultation' && (
        <p className="success">
          {operation === 'entree' ? 'Entrée' : 'Sortie'} de {result.amount}
          {result.amount === 1 ? ' unité' : ' unités'} confirmée.
        </p>
      )}
      <dl>
        <dt>Produit</dt><dd>{fiche.designation}</dd>
        <dt>Format</dt><dd>{fiche.format === 'QR' ? 'QR Code' : 'EAN-13'}</dd>
        <dt>Code</dt><dd><code>{fiche.code}</code></dd>
        <dt>Stock actuel</dt><dd><strong>{fiche.quantite}</strong></dd>
      </dl>
    </section>
  )
}

export default function App() {
  const [form, setForm] = useState(initial)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  function change(values) {
    setForm({ ...form, ...values })
    setResult(null)
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    if (pending) return
    const issue = validate(form)
    if (issue) {
      setError(issue)
      return
    }

    setPending(true)
    setResult(null)
    setError('')
    const movement = form.operation !== 'consultation'
    const fallback = movement ? messages.mouvement_non_confirme : messages.service_indisponible
    try {
      const response = await fetch('/api/scan', {
        method: 'POST', body: payload(form), signal: AbortSignal.timeout(30000),
      })
      const data = await response.json()
      if (response.ok && data.etat === 'succes' && data.fiche) {
        setResult({ ...data, amount: Number(form.quantity) })
      } else {
        setError(messages[data.etat] || fallback)
      }
    } catch {
      setError(fallback)
    } finally {
      // Un nouveau clic doit consulter la fiche sans répéter le mouvement.
      if (movement) setForm({ ...form, operation: 'consultation', quantity: '1' })
      setPending(false)
    }
  }

  return (
    <main>
      <h1>Gestion de stock</h1>
      <form onSubmit={submit}>
        <fieldset disabled={pending}>
          <legend>Identification du produit</legend>
          <div className="choices">
            <label><input type="radio" name="mode" checked={form.mode === 'manual'}
              onChange={() => change({ mode: 'manual', file: null })} /> Saisie manuelle</label>
            <label><input type="radio" name="mode" checked={form.mode === 'image'}
              onChange={() => change({ mode: 'image' })} /> Import d’image</label>
          </div>

          {form.mode === 'manual' ? (
            <div className="row">
              <label>Format
                <select value={form.format} onChange={e => change({ format: e.target.value, code: '' })}>
                  <option value="EAN13">EAN-13</option>
                  <option value="QR">QR Code</option>
                </select>
              </label>
              <label>Code produit
                <input type="text" inputMode={form.format === 'EAN13' ? 'numeric' : 'text'}
                  autoComplete="off" placeholder={form.format === 'EAN13' ? '13 chiffres' : 'Texte du QR Code'}
                  value={form.code} onChange={e => change({ code: e.target.value })} />
              </label>
            </div>
          ) : (
            <label>Image contenant un seul code (PNG ou JPEG, 5 Mo maximum)
              <input type="file" accept="image/png,image/jpeg" onChange={e => change({ file: e.target.files[0] })} />
            </label>
          )}
          <div className="row">
            <label>Opération
              <select value={form.operation} onChange={e => change({ operation: e.target.value })}>
                <option value="consultation">Consultation</option>
                <option value="entree">Entrée</option>
                <option value="sortie">Sortie</option>
              </select>
            </label>
            {form.operation !== 'consultation' && (
              <label>Quantité
                <input type="text" inputMode="numeric" value={form.quantity}
                  onChange={e => change({ quantity: e.target.value })} />
              </label>
            )}
          </div>
          <button type="submit">{pending ? 'Traitement…' : buttons[form.operation]}</button>
          <button type="button" onClick={() => change(initial)}>Réinitialiser</button>
        </fieldset>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <div aria-live="polite">{result && <Fiche result={result} />}</div>
    </main>
  )
}
