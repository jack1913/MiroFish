<template>
  <BaseDialog ref="dialog" :label="person?.name" :locked="Boolean(draft)" @close="$emit('close')">
    <template v-if="person">
      <h2>{{ person.name }}</h2>
      <p class="note">{{ [person.profession, person.stance && stanceLabel(person.stance)].filter(Boolean).join(', ') }}</p>
      <form v-if="draft" @submit.prevent="save">
        <label class="field">
          <span>{{ $t('plan.editText') }}</span>
          <textarea v-model="draft.persona" rows="10" required maxlength="5000"></textarea>
        </label>
        <label class="field">
          <span>{{ $t('plan.editStance') }}</span>
          <select v-model="draft.stance">
            <option v-for="stance in STANCES" :key="stance" :value="stance">{{ stanceLabel(stance) }}</option>
          </select>
        </label>
        <ProblemNote v-if="error" :title="$t('plan.saveFailed')">{{ error }}</ProblemNote>
        <div class="action">
          <button type="submit" class="go" :disabled="saving">{{ $t('plan.savePerson') }}</button>
          <button type="button" class="link" @click="draft = null">{{ $t('plan.cancelEdit') }}</button>
        </div>
      </form>
      <template v-else>
        <p>{{ person.bio }}</p>
        <p v-if="person.interested_topics?.length || person.knows.length" class="note">
          <template v-if="person.interested_topics?.length">{{ $t('step2.interests', { topics: person.interested_topics.join(', ') }) }}.</template>
          {{ person.knows.length ? $t('plan.knows', { names: person.knows.join(', ') }) + '.' : '' }}
        </p>
        <p v-if="person.evidence?.length" class="note">{{ $t('plan.evidence', { text: person.evidence.join(' / ') }) }}</p>
        <p class="persona">{{ person.persona }}</p>
        <div class="links">
          <button v-if="editable && !talked" type="button" class="link" @click="edit">{{ $t('plan.editPerson') }}</button>
          <button v-if="editable" type="button" class="link" @click="$emit('toggle', person.id)">
            {{ $t(person.excluded ? 'plan.include' : 'plan.exclude') }}
          </button>
          <button type="button" class="link" @click="dialog.close()">{{ $t('common.close') }}</button>
        </div>
      </template>
    </template>
  </BaseDialog>
</template>

<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { changePerson } from '../api/simulation'
import { STANCES } from '../utils/groups'
import BaseDialog from './BaseDialog.vue'
import ProblemNote from './ProblemNote.vue'

const { t } = useI18n()

const props = defineProps({
  simulationId: { type: String, required: true },
  person: Object,
  editable: Boolean,
  // 发过言的人物不能再修改描述
  talked: Boolean
})

const emit = defineEmits(['toggle', 'changed', 'close'])

const dialog = ref(null)
const draft = ref(null) // { persona, stance }
const saving = ref(false)
const error = ref('')

const stanceLabel = (stance) => t(`step2.stance_${stance}`)

const edit = () => {
  error.value = ''
  draft.value = { persona: props.person.persona, stance: props.person.stance }
}

const save = async () => {
  saving.value = true
  // 等待期间对话框可能已关闭，或打开了另一个人
  const saved = draft.value
  const { id } = props.person
  const persona = saved.persona.trim()
  const { stance } = saved
  try {
    await changePerson(props.simulationId, id, { persona, stance })
    emit('changed', { id, persona, stance })
    if (draft.value === saved) draft.value = null
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

const showModal = () => {
  draft.value = null
  dialog.value.showModal()
}

defineExpose({ showModal })
</script>

<style scoped>
.persona {
  white-space: pre-line;
}
</style>
