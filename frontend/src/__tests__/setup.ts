// jsdom has no matchMedia or scrollTo; PrimeVue and the router call them.
window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia
window.scrollTo = () => {}
