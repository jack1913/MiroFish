/** 技术日志，在"技术细节"中显示 */
import { reactive } from 'vue'

const MAX_LINES = 200

export const logs = reactive([])

export const addLog = (msg) => {
  if (!msg || logs[logs.length - 1]?.msg === msg) return
  logs.push({ time: new Date().toLocaleTimeString('en-GB'), msg })
  if (logs.length > MAX_LINES) logs.shift()
}
