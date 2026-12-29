const { page, out, film } = FRAMES
const simple = ["banner", "files", "snippets", "screenshots", "theme", ...Array.from({ length: film }, (_, i) => `film-${i}`)]
const looks = { dark: simple, light: simple, blood: ["social", "clipboard", "theme"] }
for (const [look, ids] of Object.entries(looks)) {
  await withTab(`${page}?look=${look}&film=${film}`, async p => {
    await p.setViewportSize({ width: 1920, height: 1080 })
    await p.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode())) })
    for (const id of ids) await p.locator(`#${id}`).screenshot({ path: `${out}/${look}-${id}.png` })
  })
}
return Object.values(looks).flat().length
