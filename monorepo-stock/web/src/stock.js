export const messages = {
  demande_invalide: 'Demande invalide. Vérifie les champs et le format du fichier.',
  code_illisible: 'Code illisible. Choisis une image avec un seul code bien visible.',
  code_non_conforme: 'Code non conforme. Vérifie la valeur et le format choisis.',
  produit_absent: 'Produit absent du catalogue. Vérifie le code saisi.',
  stock_insuffisant: 'Stock insuffisant. La sortie a été refusée, le stock reste inchangé.',
  service_indisponible: 'Service indisponible. Réessaie dans quelques instants.',
  mouvement_non_confirme: 'Mouvement non confirmé. Consulte le stock avant de réessayer.',
}

export function imageError(file) {
  if (!file) return 'Choisis une image à lire.'
  if (!['image/jpeg', 'image/png'].includes(file.type) || file.size > 5242880 || !file.size)
    return 'Choisis une image PNG ou JPEG de 5 Mo maximum.'
  return ''
}

export function validate({ mode, format, code, file, operation, quantity }) {
  if (mode === 'image') {
    const issue = imageError(file)
    if (issue) return issue
  } else {
    if (!code) return 'Saisis un code produit.'
    if (format === 'EAN13' && !/^[0-9]{13}$/.test(code)) return 'Un EAN-13 contient exactement 13 chiffres.'
  }
  if (operation !== 'consultation' &&
      (!/^[0-9]{1,10}$/.test(quantity) || Number(quantity) < 1 || Number(quantity) > 2147483647))
    return 'Indique une quantité entière strictement positive.'
  return ''
}

export function payload({ mode, format, code, file, operation, quantity }) {
  const data = new FormData()
  data.set('operation', operation)
  if (operation !== 'consultation') data.set('quantite', quantity)
  if (mode === 'image') data.set('file', file)
  else {
    data.set('format', format)
    data.set('code', code)
  }
  return data
}
