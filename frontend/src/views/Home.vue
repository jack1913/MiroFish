<template>
  <div class="home">
    <header class="topbar">
      <span class="brand">MIROFISH</span>
      <div class="topbar-links">
        <LanguageSwitcher />
        <a href="https://github.com/666ghj/MiroFish" target="_blank" rel="noopener">GitHub</a>
      </div>
    </header>

    <main class="page">
      <section class="intro">
        <div>
          <h1>{{ $t('home.title') }}</h1>
          <p>{{ $t('home.lead') }}</p>
        </div>
        <img src="../assets/logo/MiroFish_logo_left.jpeg" alt="" />
      </section>

      <div class="workspace">
        <form class="steps" novalidate @submit.prevent="startSimulation">
          <!-- 1. 准备文档 -->
          <section class="step">
            <span class="step-number" aria-hidden="true">1</span>
            <div class="step-body">
              <h2>{{ $t('home.prepareTitle') }} <small>{{ $t('home.prepareOptional') }}</small></h2>
              <p>{{ $t('home.prepareText') }}</p>
              <a class="button-secondary" :href="`${skillUrl}.skill`" download>{{ $t('home.skillDownload') }}</a>
              <details>
                <summary>{{ $t('home.skillHowTo') }}</summary>
                <ul>
                  <li>{{ $t('home.skillDesktop') }}</li>
                  <li>
                    {{ $t('home.skillBrowser') }}
                    <a :href="`${skillUrl}.zip`" download>{{ $t('home.skillZip') }}</a>
                  </li>
                  <li>{{ $t('home.skillUse') }}</li>
                </ul>
              </details>
            </div>
          </section>

          <!-- 2. 上传文档 -->
          <section class="step" :class="{ done: files.length > 0 }">
            <span class="step-number" aria-hidden="true">{{ files.length > 0 ? '✓' : '2' }}</span>
            <div class="step-body">
              <h2 id="files-title">{{ $t('home.filesTitle') }}</h2>

              <ul v-if="files.length > 0" class="files">
                <li v-for="(file, index) in files" :key="index">
                  <span>{{ file.name }}</span>
                  <button
                    type="button"
                    :aria-label="$t('home.removeFile', { name: file.name })"
                    @click="files.splice(index, 1)"
                  >×</button>
                </li>
              </ul>

              <label
                class="dropzone"
                :class="{ active: isDragOver, compact: files.length > 0, missing: showMissing && files.length === 0 }"
                @dragover.prevent="isDragOver = true"
                @dragleave.prevent="isDragOver = false"
                @drop.prevent="handleDrop"
              >
                <input
                  ref="fileInput"
                  type="file"
                  multiple
                  accept=".pdf,.md,.txt"
                  aria-labelledby="files-title"
                  :aria-invalid="showMissing && files.length === 0"
                  @change="handleFileSelect"
                />
                <strong>{{ files.length > 0 ? $t('home.addMoreFiles') : $t('home.dropFiles') }}</strong>
                <span v-if="files.length === 0">{{ $t('home.fileFormats') }}</span>
              </label>
              <p v-if="rejectedFiles.length > 0" class="problem" role="alert">
                {{ $t('home.rejectedFiles', { names: rejectedFiles.join(', ') }) }}
              </p>
              <p v-else-if="showMissing && files.length === 0" class="problem" role="alert">
                {{ $t('home.missingFile') }}
              </p>
            </div>
          </section>

          <!-- 3. 模拟需求 -->
          <section class="step" :class="{ done: question.trim() }">
            <span class="step-number" aria-hidden="true">{{ question.trim() ? '✓' : '3' }}</span>
            <div class="step-body">
              <h2><label for="question">{{ $t('home.questionTitle') }}</label></h2>
              <p id="question-hint">{{ $t('home.questionHint') }}</p>
              <textarea
                id="question"
                ref="questionInput"
                v-model="question"
                rows="4"
                aria-describedby="question-hint"
                :aria-invalid="showMissing && !question.trim()"
                :class="{ missing: showMissing && !question.trim() }"
                :placeholder="$t('home.questionExample')"
              ></textarea>
              <p v-if="showMissing && !question.trim()" class="problem" role="alert">
                {{ $t('home.missingQuestion') }}
              </p>
              <details>
                <summary>{{ $t('home.evidenceTitle') }}</summary>
                <p id="evidence-hint">{{ $t('home.evidenceHint') }}</p>
                <textarea
                  v-model="evidence"
                  rows="6"
                  :aria-label="$t('home.evidenceTitle')"
                  aria-describedby="evidence-hint"
                  :placeholder="$t('home.evidenceExample')"
                ></textarea>
              </details>
              <button type="submit" class="button-primary">{{ $t('home.start') }}</button>
            </div>
          </section>
        </form>

        <aside class="next">
          <h2>{{ $t('home.nextTitle') }}</h2>
          <dl>
            <template v-for="item in ['People', 'Discussion', 'Report', 'Talk']" :key="item">
              <dt>{{ $t(`home.next${item}`) }}</dt>
              <dd>{{ $t(`home.next${item}Text`) }}</dd>
            </template>
          </dl>
          <p>{{ $t('home.duration') }}</p>
          <p>{{ $t('home.limits') }}</p>
        </aside>
      </div>

      <HistoryDatabase />
    </main>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import HistoryDatabase from '../components/HistoryDatabase.vue'
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
import { setPendingUpload } from '../store/pendingUpload.js'

const router = useRouter()

const skillUrl = `${import.meta.env.VITE_API_BASE_URL || ''}/api/skill/mirofish-brief`
const FILE_TYPES = ['pdf', 'md', 'txt']

const files = ref([])
const rejectedFiles = ref([])
const question = ref('')
const evidence = ref('')
const isDragOver = ref(false)
const showMissing = ref(false)
const fileInput = ref(null)
const questionInput = ref(null)

const addFiles = (added) => {
  const accepted = (file) => FILE_TYPES.includes(file.name.split('.').pop().toLowerCase())
  files.value.push(...added.filter(accepted))
  rejectedFiles.value = added.filter(file => !accepted(file)).map(file => file.name)
}

const handleFileSelect = (event) => {
  addFiles(Array.from(event.target.files))
  // 允许再次选择刚刚移除的同一个文件
  event.target.value = ''
}

const handleDrop = (event) => {
  isDragOver.value = false
  addFiles(Array.from(event.dataTransfer.files))
}

// 立即跳转，API 调用在 Process 页面进行
const startSimulation = () => {
  if (files.value.length === 0 || !question.value.trim()) {
    showMissing.value = true
    const target = files.value.length === 0 ? fileInput : questionInput
    target.value.focus()
    return
  }
  setPendingUpload(files.value, question.value, evidence.value)
  router.push({ name: 'Process', params: { projectId: 'new' } })
}
</script>

<style scoped>
details {
  margin: 16px 0 24px;
}

summary {
  width: fit-content;
  margin-bottom: 8px;
  cursor: pointer;
}

.home {
  --ink: #000;
  --muted: #595959;
  --line: #D9D9D9;
  --surface: #F5F5F5;
  --accent: #FF5722;
  --problem: #B32D00;
  --mono: 'JetBrains Mono', monospace;

  min-height: 100vh;
  background: #FFF;
  color: var(--ink);
  font-family: 'Space Grotesk', 'Noto Sans SC', system-ui, sans-serif;
  font-size: 1rem;
  line-height: 1.55;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 60px;
  padding: 0 40px;
  border-bottom: 1px solid var(--line);
}

.brand {
  font-family: var(--mono);
  font-weight: 800;
  font-size: 1.2rem;
  letter-spacing: 1px;
}

.topbar-links {
  display: flex;
  align-items: center;
  gap: 20px;
}

a {
  color: inherit;
}

.page {
  max-width: 1120px;
  margin: 0 auto;
  padding: 40px 40px 80px;
}

.intro {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 48px;
  margin-bottom: 40px;
}

.intro h1 {
  max-width: 18em;
  margin-bottom: 12px;
  font-size: 2.5rem;
  font-weight: 500;
  line-height: 1.15;
  letter-spacing: -0.02em;
  text-wrap: balance;
}

.intro p {
  max-width: 40em;
  color: var(--muted);
  font-size: 1.1rem;
}

.intro img {
  width: 220px;
  flex-shrink: 0;
}

.workspace {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: 64px;
  align-items: start;
}

/* 步骤 */
.step {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 20px;
  position: relative;
  padding-bottom: 36px;
}

.step:not(:last-child)::before {
  content: '';
  position: absolute;
  top: 36px;
  bottom: 0;
  left: 17px;
  width: 2px;
  background: var(--line);
}

.step-number {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border: 2px solid var(--ink);
  background: #FFF;
  font-family: var(--mono);
  font-weight: 700;
}

.step.done .step-number {
  background: var(--ink);
  color: #FFF;
}

.step h2 {
  margin: 3px 0 6px;
  font-size: 1.25rem;
  font-weight: 600;
  line-height: 1.5;
}

.step h2 small {
  color: var(--muted);
  font-size: 0.95rem;
  font-weight: 400;
}

.step p {
  max-width: 38em;
  margin-bottom: 14px;
  color: var(--muted);
}

.step details {
  margin-top: 12px;
}

.step summary {
  width: fit-content;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.step details ul {
  max-width: 38em;
  padding: 10px 0 0 20px;
}

.step details li + li {
  margin-top: 6px;
}

.button-secondary,
.button-primary {
  display: inline-block;
  border: 2px solid var(--ink);
  font: inherit;
  font-weight: 600;
  text-decoration: none;
  cursor: pointer;
}

.button-secondary {
  padding: 8px 16px;
}

.button-secondary:hover {
  background: var(--ink);
  color: #FFF;
}

.button-primary {
  width: 100%;
  margin-top: 14px;
  padding: 15px 24px;
  background: var(--ink);
  color: #FFF;
  font-size: 1.1rem;
}

.button-primary:hover {
  border-color: var(--accent);
  background: var(--accent);
  color: #000;
}

.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
  min-height: 120px;
  padding: 16px;
  border: 2px dashed #8C8C8C;
  background: var(--surface);
  text-align: center;
  cursor: pointer;
}

.dropzone.compact {
  min-height: 0;
  padding: 10px 16px;
}

.dropzone span {
  color: var(--muted);
}

.dropzone:hover,
.dropzone.active {
  border-color: var(--ink);
}

.dropzone.active {
  border-style: solid;
}

.dropzone input {
  position: absolute;
  inset: 0;
  opacity: 0;
  pointer-events: none;
}

.files {
  margin-bottom: 8px;
  list-style: none;
}

.files li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 4px 4px 14px;
  border: 1px solid var(--line);
  overflow-wrap: anywhere;
}

.files li + li {
  border-top: 0;
}

.files button {
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  border: 0;
  background: none;
  font-size: 1.3rem;
  cursor: pointer;
}

.files button:hover {
  background: var(--surface);
}

textarea {
  display: block;
  width: 100%;
  padding: 14px;
  border: 2px solid #8C8C8C;
  border-radius: 0;
  color: inherit;
  font: inherit;
  resize: vertical;
}

textarea::placeholder {
  color: #707070;
}

.missing {
  border-color: var(--problem);
}

.step .problem {
  margin: 8px 0 0;
  color: var(--problem);
}

:is(a, button, textarea, summary):focus-visible,
.dropzone:focus-within:has(:focus-visible) {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

/* 之后会发生什么 */
.next {
  padding-top: 3px;
}

.next h2 {
  margin-bottom: 14px;
  font-size: 1.25rem;
  font-weight: 600;
}

.next dt {
  font-weight: 600;
}

.next dd {
  margin-bottom: 14px;
}

.next dd,
.next p {
  color: var(--muted);
}

.next p {
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.next p + p {
  margin-top: 14px;
}

@media (max-width: 860px) {
  .topbar {
    padding: 0 20px;
  }

  .page {
    padding: 28px 20px 56px;
  }

  .intro h1 {
    font-size: 1.9rem;
  }

  .intro img {
    display: none;
  }

  .workspace {
    grid-template-columns: minmax(0, 1fr);
    gap: 24px;
  }

  .step {
    gap: 14px;
  }
}
</style>
