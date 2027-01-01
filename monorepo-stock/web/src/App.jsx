import { useEffect, useRef, useState } from 'react'
import { imageError, messages, payload, validate } from './stock'

const initial = {
  mode: 'manual', format: 'EAN13', code: '', file: null,
  operation: 'consultation', quantity: '1',
}

const buttons = {
  consultation: 'Consulter le stock',
  entree: 'Confirmer l’entrée',
  sortie: 'Confirmer la sortie',
}

function Icon({ name }) {
  const paths = {
    scan: 'M8 3H4a1 1 0 0 0-1 1v4m13-5h4a1 1 0 0 1 1 1v4M3 16v4a1 1 0 0 0 1 1h4m8 0h4a1 1 0 0 0 1-1v-4M7 8v8m3-8v8m4-8v8m3-8v8',
    keyboard: 'M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15.5h8',
    image: 'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM3 17l5-5 4 4 5-6 4 5M10 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z',
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  )
}

function ImagePicker({ file, onChange }) {
  const preview = useRef(null)
  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    preview.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [file])

  return (
    <label className="upload">
      <input type="file" accept="image/png,image/jpeg" aria-label="Choisir une image"
        onChange={event => {
          const next = event.target.files[0]
          if (next) onChange(next)
          event.target.value = ''
        }} />
      {file ? (
        <>
          <img ref={preview} alt="Aperçu du code" onError={() => onChange(null)} />
          <span>
            <strong>{file.name}</strong>
            <small>{Math.ceil(file.size / 1024)} Ko</small>
            <b>Changer d’image</b>
          </span>
        </>
      ) : (
        <span>
          <b>Choisir une image</b> ou la déposer ici
          <small>Un seul code · PNG ou JPEG · 5 Mo max.</small>
        </span>
      )}
    </label>
  )
}

function Fiche({ result }) {
  const { fiche, operation } = result
  return (
    <section>
      <div className="product">
        <div>
          <h2>{fiche.designation}</h2>
          <span className="format">{fiche.format === 'QR' ? 'QR Code' : 'EAN-13'}</span>
          <code>{fiche.code}</code>
        </div>
        <div className="stock">
          Stock actuel
          <div><strong>{fiche.quantite}</strong> {fiche.quantite > 1 ? 'unités' : 'unité'}</div>
        </div>
      </div>
      {operation !== 'consultation' && (
        <p className="success">
          {operation === 'entree' ? 'Entrée' : 'Sortie'} de {result.amount}
          {result.amount === 1 ? ' unité' : ' unités'} confirmée.
        </p>
      )}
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
    if ('mode' in values || 'code' in values || 'file' in values) setResult(null)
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
      <h1><Icon name="scan" /> Gestion de stock</h1>
      <form onSubmit={submit}>
        <fieldset disabled={pending}>
          <legend className="hidden">Identification du produit</legend>
          <div className="choices">
            <label><input type="radio" name="mode" checked={form.mode === 'manual'}
              onChange={() => change({ mode: 'manual', file: null })} />
              <Icon name="keyboard" /> Saisie manuelle</label>
            <label><input type="radio" name="mode" checked={form.mode === 'image'}
              onChange={() => change({ mode: 'image' })} />
              <Icon name="image" /> Import d’image</label>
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
            <ImagePicker file={form.file} onChange={file => {
              const issue = file ? imageError(file) : 'Image illisible. Choisis un autre fichier PNG ou JPEG.'
              change({ file: issue ? null : file })
              if (issue) setError(issue)
            }} />
          )}
          <div className="row operation">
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
          <div className="actions">
            <button type="submit">{pending ? 'Traitement…' : buttons[form.operation]}</button>
            <button type="button" onClick={() => change(initial)}>Réinitialiser</button>
          </div>
        </fieldset>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <div aria-live="polite">{result && <Fiche result={result} />}</div>
    </main>
  )
}
