// Imported as a classic script in the dedicated engine Worker.
function mountFiles({paths, files, saves}) {
  function qualified(path) {
    if (typeof path !== 'string' || /[\\:\x00]/.test(path) ||
        path.split('/').some(part => !part || part === '.' || part === '..'))
      throw Error('Unsafe virtual path')
    return '/game/' + path
  }
  if (paths.length !== files.length) throw Error('Invalid file listing')
  paths.forEach((path, i) => VLFS.registerBlobFile(qualified(path), files[i]))
  for (const [path, bytes] of saves) {
    if (!path.startsWith('savedata/')) throw Error('Unexpected save path')
    VLFS.registerOverlayFile(qualified(path), new Uint8Array(bytes))
  }
  function persist(path, bytes) {
    if (path.startsWith('/game/savedata/'))
      postMessage({persist: path.slice('/game/'.length), bytes})
  }
  VLFS.onWriteClose = persist
  VLFS.onUnlink = path => persist(path, null)
}
