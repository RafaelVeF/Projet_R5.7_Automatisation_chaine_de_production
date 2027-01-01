import { useEffect, useRef, useState } from 'react'
import { examples, messages, payload, validate } from './stock'
import './App.css'

const paths = {
  scan: 'M8 3H4Q3 3 3 4V8 M16 3H20Q21 3 21 4V8 M3 16V20Q3 21 4 21H8 M16 21H20Q21 21 21 20V16 M7 8V16 M10 8V16 M14 8V16 M17 8V16',
  cube: 'M12 2 3 7v10l9 5 9-5V7L12 2ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
  search: 'M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0Z',
  add: 'M12 5v14M5 12h14', remove: 'M5 12h14', right: 'M4 12h16M14 6l6 6-6 6',
  upload: 'M4 16v4h16v-4M12 15V3M7 8l5-5 5 5',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2M12 17h.01',
  keyboard: 'M2 5h20v14H2zM6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15h8',
  reset: 'M4 5v6h6M4 11a8 8 0 1 1 2 7',
  close: 'M6 6l12 12M18 6 6 18', check: 'M4 12l5 5L20 6',
}
function Icon({name}) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]}/></svg>
}
const actions = [
  ['consultation', 'Consulter', 'search', 'Consulter le stock'],
  ['entree', 'Entrée', 'add', 'Confirmer l’entrée'],
  ['sortie', 'Sortie', 'remove', 'Confirmer la sortie'],
]
const initial = {mode: 'manual', format: 'EAN13', code: '', file: null, operation: 'consultation', quantity: '1'}
const formatName = value => value === 'EAN13' ? 'EAN-13' : 'QR Code'

function Sheet({result, pending, error}) {
  const product = result?.fiche
  return <section className="sheet" aria-live="polite" aria-busy={pending}>
    <h2><Icon name="cube"/>Fiche produit</h2>
    {product ? <div className="details">
      <div className="tag">{formatName(product.format)}</div>
      <h3>{product.designation}</h3>
      <code>{product.code}</code>
      <div className="amount">Stock disponible<strong>{product.quantite} <small>{product.quantite === 1 ? 'unité' : 'unités'}</small></strong></div>
      <div className="confirmed"><Icon name="check"/>{result.operation === 'consultation' ? 'Fiche consultée' :
        (result.operation === 'entree' ? 'Entrée' : 'Sortie') + ' confirmée · ' + result.amount + (result.amount === 1 ? ' unité' : ' unités')}</div>
    </div> : <div className="empty">
      <div className="parcel" aria-hidden="true"><div className="lid"/><div className="side"/><div className="front"/><i/></div>
      <h3>{pending ? 'Traitement en cours…' : error ? 'Opération interrompue' : 'En attente d’un code'}</h3>
      <p>{error || 'Saisis un code ou importe une image pour afficher la fiche et le stock disponible.'}</p>
    </div>}
  </section>
}

export default function App() {
  const [form, set] = useState(initial)
  const [pending, busy] = useState(false)
  const [result, show] = useState(null)
  const [error, fail] = useState('')
  const preview = useRef(null)
  const guide = useRef(null)
  const lock = useRef(false)
  const {mode, format, code, file, operation, quantity} = form
  useEffect(() => {
    const url = file ? URL.createObjectURL(file) : ''
    if (preview.current) preview.current.src = url
    return () => { if (url) URL.revokeObjectURL(url) }
  }, [file])

  function change(values) {
    if (lock.current) return
    set(current => ({...current, ...values}))
    show(null)
    fail('')
  }

  async function submit(event) {
    event.preventDefault()
    if (lock.current) return
    const issue = validate(form)
    if (issue) { fail(issue); return }
    lock.current = true
    busy(true)
    show(null)
    fail('')
    const fallback = operation === 'consultation' ? 'service_indisponible' : 'mouvement_non_confirme'
    try {
      const response = await fetch('/api/scan', {method: 'POST', body: payload(form), signal: AbortSignal.timeout(30000)})
      const data = await response.json()
      if (response.ok && data.etat === 'succes' && data.fiche)
        show({...data, amount: Number(quantity)})
      else fail(messages[data.etat] || messages[fallback])
    } catch { fail(messages[fallback]) }
    finally {
      if (operation !== 'consultation') set(current => ({...current, operation: 'consultation', quantity: '1'}))
      lock.current = false
      busy(false)
    }
  }

  return <>
    <header><div className="wrap bar">
      <div className="brand"><Icon name="scan"/>Repère</div>
      <button className="guide" onClick={() => guide.current.showModal()}><Icon name="help"/>Guide rapide</button>
    </div></header>
    <main className="wrap">
      <div className="intro"><h1>Gestion du stock</h1>
        <button className="reset" disabled={pending} onClick={() => change(initial)}><Icon name="reset"/>Réinitialiser</button>
      </div>
      <div className="layout">
        <form onSubmit={submit}>
          <fieldset disabled={pending}>
            <h2>Identification du produit</h2>
            <div className="modes">
              {['manual','image'].map((m,i) => <button key={m} type="button" aria-pressed={mode === m}
                onClick={() => change({mode:m, file:null})}><Icon name={i ? 'upload' : 'keyboard'}/>{i ? 'Importer une image' : 'Saisie manuelle'}</button>)}
            </div>
            {mode === 'manual' ? <div className="entry">
              <label>Format<select value={format} onChange={e => change({format:e.target.value,code:''})}>
                <option value="EAN13">EAN-13</option><option value="QR">QR Code</option>
              </select></label>
              <label>Code produit<input type="text" inputMode={format === 'EAN13' ? 'numeric' : 'text'}
                placeholder={format === 'EAN13' ? '13 chiffres' : 'Texte du QR Code'} autoComplete="off"
                value={code} onChange={e => change({code:e.target.value})}/></label>
            </div> : <label className="drop" onDragOver={e => e.preventDefault()}
              onDrop={e => { e.preventDefault(); change({file:e.dataTransfer.files[0]}) }}>
              <input type="file" accept="image/png,image/jpeg" onChange={e => change({file:e.target.files[0]})}/>
              {file ? <img ref={preview} alt="Aperçu du fichier"/> : <Icon name="upload"/>}
              <span>{file?.name || 'Dépose une image ou clique ici'}<small>PNG ou JPEG · 5 Mo maximum · un seul code</small></span>
            </label>}
            <div className="action-title">Opération</div>
            <div className="actions">
              {actions.map(([key,label,icon]) => <button key={key} type="button" aria-pressed={operation === key}
                onClick={() => change({operation:key})}><Icon name={icon}/>{label}</button>)}
            </div>
            {operation !== 'consultation' && <label className="quantity">Quantité à {operation === 'entree' ? 'ajouter' : 'retirer'}
              <input type="text" inputMode="numeric" value={quantity} onChange={e => change({quantity:e.target.value})}/></label>}
            {error && <div role="alert">{error}</div>}
            <button type="submit" className="primary">{pending ? 'Traitement…' : actions.find(a => a[0] === operation)[3]}<Icon name="right"/></button>
          </fieldset>
        </form>
        <Sheet pending={pending} result={result} error={error}/>
      </div>
      <section className="examples">
        <h2>Codes de démonstration</h2>
        <div>{examples.map(([kind, value, label]) => <button key={value} disabled={pending} onClick={() => {
          change({...initial,format:kind,code:value})
          document.querySelector('form').scrollIntoView({block:'nearest'})
        }}><span><b>{label}</b><small>{formatName(kind)} · {value}</small></span><Icon name="right"/></button>)}</div>
      </section>
    </main>
    <dialog ref={guide}>
      <div className="intro"><h2>Guide rapide</h2><button aria-label="Fermer" onClick={() => guide.current.close()}><Icon name="close"/></button></div>
      <p>Choisis un exemple pour remplir le formulaire, saisis un code ou importe une seule image PNG ou JPEG. Les espaces et la casse d’un QR comptent.</p>
      <p>Consulte la fiche pour vérifier le produit. Pour modifier son stock, choisis Entrée ou Sortie, indique une quantité positive et confirme.</p>
      <p>Une sortie supérieure au stock est refusée. Si un mouvement reste sans confirmation, vérifie le stock avant toute nouvelle tentative.</p>
    </dialog>
  </>
}
