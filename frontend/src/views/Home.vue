<template>
  <header class="top">
    <BrandLink />
    <a href="https://github.com/666ghj/MiroFish" target="_blank" rel="noopener">GitHub</a>
    <DropMenu :label="language"><LanguageOptions /></DropMenu>
  </header>

  <main class="page home">
    <section class="you">
      <h1>{{ $t('home.title') }}</h1>
      <p class="lead">{{ $t('home.lead') }}</p>

      <section class="skill">
        <h2>{{ $t('home.noDocument') }}</h2>
        <p>{{ $t('home.prepareShort') }}</p>
        <div class="action">
          <a class="go second" :href="`${skillUrl}.skill`" download>{{ $t('home.skillDownload') }}</a>
          <button type="button" class="link" @click="skillDialog.showModal()">{{ $t('home.skillHowTo') }}</button>
        </div>
      </section>

      <form novalidate @submit.prevent="startSimulation">
        <ul v-if="files.length > 0" class="files">
          <li v-for="(file, index) in files" :key="index">
            <span>{{ file.name }}</span>
            <button type="button" class="link" :aria-label="$t('home.removeFile', { name: file.name })" @click="files.splice(index, 1)">{{ $t('home.remove') }}</button>
          </li>
        </ul>
        <label
          class="drop"
          :class="{ active: isDragOver, compact: files.length > 0, missing: showMissing && noDocument }"
          @dragover.prevent="isDragOver = true"
          @dragleave.prevent="isDragOver = false"
          @drop.prevent="handleDrop"
        >
          <input
            ref="fileInput"
            class="hidden-label"
            type="file"
            multiple
            accept=".pdf,.md,.txt"
            :aria-invalid="showMissing && noDocument"
            @change="handleFileSelect"
          />
          <b>{{ $t(files.length > 0 ? 'home.addMoreFiles' : 'home.dropFiles') }}</b>
          <span v-if="files.length === 0" class="note">{{ $t('home.fileFormats') }}</span>
        </label>
        <p v-if="rejectedFiles.length > 0" class="against under" role="alert">{{ $t('home.rejectedFiles', { names: rejectedFiles.join(', ') }) }}</p>
        <p v-else-if="showMissing && noDocument" class="against under" role="alert">{{ $t('home.missingFile') }}</p>

        <p v-if="!pasting" class="under"><button type="button" class="link" @click="pasting = true">{{ $t('home.paste') }}</button></p>
        <label v-else class="field">
          <span>{{ $t('home.pasteTitle') }}</span>
          <textarea v-model="pasted" rows="7" :placeholder="$t('home.pasteExample')"></textarea>
        </label>

        <label class="field question">
          <span>{{ $t('home.questionTitle') }}</span>
          <textarea ref="questionInput" v-model="question" rows="4" :aria-invalid="showMissing && !question.trim()" :placeholder="$t('home.questionExample')"></textarea>
        </label>
        <p v-if="showMissing && !question.trim()" class="against under" role="alert">{{ $t('home.missingQuestion') }}</p>

        <p v-if="!addingEvidence" class="under"><button type="button" class="link" @click="addingEvidence = true">{{ $t('home.addQuotes') }}</button></p>
        <template v-else>
          <label class="field">
            <span>{{ $t('home.evidenceTitle') }}</span>
            <textarea v-model="evidence" rows="6" aria-describedby="evidence-hint" :placeholder="$t('home.evidenceExample')"></textarea>
          </label>
          <p id="evidence-hint" class="note under">{{ $t('home.evidenceHint') }}</p>
        </template>

        <div class="action"><button type="submit" class="go">{{ $t('home.start') }}</button></div>
        <p class="note limits">{{ $t('home.limits') }}</p>
      </form>
    </section>

    <section class="results">
      <p v-if="pendingUpload.readProjectId" class="continue">
        {{ $t('home.documentRead') }}
        <router-link :to="{ name: 'Process', params: { projectId: pendingUpload.readProjectId } }">{{ $t('home.continue') }}</router-link>
      </p>
      <HistoryDatabase />
    </section>

    <BaseDialog ref="skillDialog" :label="$t('home.skillHowTo')">
      <h2>{{ $t('home.skillHowTo') }}</h2>
      <p>{{ $t('home.prepareText') }}</p>
      <ol class="install">
        <li><a :href="`${skillUrl}.skill`" download>{{ $t('home.skillDownload') }}</a></li>
        <li>
          {{ $t('home.skillDesktop') }}<br />
          {{ $t('home.skillBrowser') }} <a :href="`${skillUrl}.zip`" download>{{ $t('home.skillZip') }}</a>
        </li>
        <li>{{ $t('home.skillUse') }}</li>
        <li>{{ $t('home.skillReturn') }}</li>
      </ol>
      <div class="links"><button type="button" class="link" @click="skillDialog.close()">{{ $t('common.close') }}</button></div>
    </BaseDialog>
  </main>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import HistoryDatabase from '../components/HistoryDatabase.vue'
import BaseDialog from '../components/BaseDialog.vue'
import BrandLink from '../components/BrandLink.vue'
import DropMenu from '../components/DropMenu.vue'
import LanguageOptions from '../components/LanguageOptions.vue'
import { availableLocales } from '../i18n'
import pendingUpload, { setPendingUpload } from '../store/pendingUpload.js'

const router = useRouter()
const { locale } = useI18n()
const language = computed(() => availableLocales.find(item => item.key === locale.value)?.label || locale.value)

const skillUrl = `${import.meta.env.VITE_API_BASE_URL || ''}/api/skill/mirofish-brief`
const FILE_TYPES = ['pdf', 'md', 'txt']

const files = ref([])
const rejectedFiles = ref([])
const question = ref('')
const evidence = ref('')
const isDragOver = ref(false)
const showMissing = ref(false)
const addingEvidence = ref(false)
const pasting = ref(false)
const pasted = ref('')
const skillDialog = ref(null)
const fileInput = ref(null)
const questionInput = ref(null)
const noDocument = computed(() => files.value.length === 0 && !pasted.value.trim())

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
  // 粘贴的文字作为普通文件上传
  const documents = [...files.value]
  if (pasted.value.trim()) documents.push(new File([pasted.value], 'notes.txt', { type: 'text/plain' }))
  if (documents.length === 0 || !question.value.trim()) {
    showMissing.value = true
    const target = documents.length === 0 ? fileInput : questionInput
    target.value.focus()
    return
  }
  setPendingUpload(documents, question.value, evidence.value)
  router.push({ name: 'Process', params: { projectId: 'new' } })
}
</script>

<style scoped>
.top {
  display: flex;
  align-items: center;
  gap: 40px;
  max-width: 1240px;
  height: 76px;
  margin: 0 auto;
  padding: 0 40px;
  font-size: 18px;
}

.top > a:nth-child(2) {
  margin-left: auto;
  color: var(--text);
}

.home {
  grid-template-columns: minmax(0, 560px) minmax(0, 1fr);
}

h1 {
  max-width: 11em;
  font-size: 48px;
}

.lead {
  max-width: 27em;
  margin-top: var(--s4);
  font-size: 21px;
}

.skill {
  margin-top: 32px;
  padding: 20px 24px 24px;
  border: 1px solid var(--line);
  border-radius: 8px;
}

.skill h2 {
  font-size: 24px;
}

.skill p {
  margin-top: var(--s2);
}

.skill .action {
  margin-top: var(--s3);
}

.install {
  margin-top: var(--s3);
  padding-left: 1.3em;
  list-style: decimal;
}

.install li + li {
  margin-top: 12px;
}

form {
  margin-top: 32px;
}

.files li {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
  overflow-wrap: anywhere;
}

.files + .drop {
  margin-top: var(--s3);
}

.drop {
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  min-height: 112px;
  padding: 20px 26px;
  border: 2px dashed var(--field);
  border-radius: 6px;
  cursor: pointer;
}

.drop b {
  font-size: 22px;
}

.drop.compact {
  min-height: 0;
  padding: 12px 20px;
}

.drop.compact b {
  font-size: 19px;
}

.drop:hover,
.drop.active {
  border-color: var(--fish);
}

.drop.active {
  border-style: solid;
}

.drop.missing {
  border-color: var(--against);
}

.drop:focus-within:has(:focus-visible) {
  outline: 3px solid var(--fish);
  outline-offset: 3px;
}

.under {
  margin-top: 10px;
}

.question {
  margin-top: 32px;
}

.question > span {
  font-size: 22px;
}

.limits {
  margin-top: var(--s3);
}

.continue {
  margin-bottom: var(--s5);
}

@media (max-width: 900px) {
  .top {
    gap: 22px;
    height: 64px;
    padding: 0 20px;
  }
}
</style>
