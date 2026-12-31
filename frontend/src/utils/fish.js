/** 名字旁的鱼：支持者实心朝左，反对者红色朝右，中立者空心，旁观者虚线 */
const SOLID = '<path fill="currentColor" d="M1.5 13C6 6.6 11 4.4 16 3.7 19 1 24 .2 28.5 1.2L27 4.4c5 1.2 8.6 3.3 11.2 5.9C40.5 8.5 43.5 5 47 3.6 45.3 9 45.3 16.5 47 22 43.5 20.8 40.5 17.5 38.2 15.4 33 20 26 22.3 19 21.8 11 21.3 5 18 1.5 13Z"/><circle cx="9.5" cy="11.6" r="1.7" fill="#fff"/>'
const outline = (dash) => `<path fill="#fff" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"${dash} d="M2.5 13C7 7.3 11.5 5.3 16.6 4.7 19.5 2.3 23.5 1.6 26.9 2.1L25.6 5.2c5.3 1.2 9.4 3.6 12.5 6.7C40.3 10 42.7 7 45.3 5.6 44 10 44 15.5 45.3 20 42.5 18.5 40.3 15.9 38.1 13.9 33 18.8 26 21.2 19 20.8 12 20.4 6 17.5 2.5 13Z"/><circle cx="10.3" cy="11.8" r="1.7" fill="currentColor"/>`

export const fishShape = (stance) => {
  if (stance === 'supportive' || stance === 'opposing') return SOLID
  return outline(stance === 'observer' ? ' stroke-dasharray="3 3"' : '')
}

/** 用于由 Markdown 生成的正文，那里不能使用组件 */
export const fishSvg = (stance) =>
  `<svg class="fish ${stance || 'neutral'}" viewBox="0 0 48 25" aria-hidden="true">${fishShape(stance)}</svg>`
