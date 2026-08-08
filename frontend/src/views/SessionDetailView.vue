<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { marked } from 'marked'
import api from '@/api'

interface MsgDetail {
  id: number
  role: string
  content: string
  intent: string | null
  sources: any[] | null
  feedback: string | null
  feedback_text: string | null
  follow_up_questions: string[] | null
  created_at: string
}

const route = useRoute()
const router = useRouter()
const session = ref<any>(null)
const messages = ref<MsgDetail[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    const { data } = await api.get(`/sessions/${route.params.sessionId}`)
    session.value = data.session
    messages.value = data.session.messages || []
  } catch {} finally {
    loading.value = false
  }
})

function renderMarkdown(text: string): string {
  return marked(text, { breaks: true }) as string
}

function intentLabel(i: string): string {
  const map: Record<string, string> = {
    product_inquiry: '商品咨询', after_sales: '售后', logistics: '物流',
    complaint: '投诉', chat: '闲聊', other: '其他',
  }
  return map[i] || i
}
</script>

<template>
  <div class="page">
    <header class="topbar">
      <button @click="router.push('/sessions')">← 返回列表</button>
      <div>
        <h1>{{ session?.title || '会话详情' }}</h1>
        <span class="date">{{ session?.created_at }}</span>
      </div>
    </header>

    <div v-if="loading" class="loading">加载中...</div>

    <div v-else class="conversation">
      <div
        v-for="msg in messages"
        :key="msg.id"
        :class="['msg', msg.role]"
      >
        <div class="msg-header">
          <span class="role">{{ msg.role === 'user' ? '👤 用户' : '🤖 AI' }}</span>
          <span v-if="msg.intent" class="intent-tag">{{ intentLabel(msg.intent) }}</span>
          <span class="time">{{ msg.created_at }}</span>
        </div>
        <div class="msg-body" v-html="renderMarkdown(msg.content)"></div>

        <!-- Sources -->
        <div v-if="msg.sources?.length" class="msg-sources">
          📖 参考：
          <span v-for="s in msg.sources" :key="s.doc_name" class="src-tag">
            {{ s.doc_name }}
          </span>
        </div>

        <!-- Feedback -->
        <div v-if="msg.feedback" class="msg-feedback">
          {{ msg.feedback === 'like' ? '👍 有用' : '👎 没用' }}
          <span v-if="msg.feedback_text"> — {{ msg.feedback_text }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page { max-width: 800px; margin: 0 auto; padding: 16px; }
.topbar { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; }
.topbar button { background: none; border: 1px solid #ddd; padding: 6px 12px; border-radius: 6px; cursor: pointer; }
.topbar h1 { font-size: 20px; }
.date { font-size: 12px; color: #999; }
.conversation { display: flex; flex-direction: column; gap: 16px; }
.msg { background: #fff; border-radius: 10px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }
.msg.user { border-left: 3px solid #ff5000; }
.msg.assistant { border-left: 3px solid #4caf50; }
.msg-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 13px; }
.role { font-weight: 600; }
.intent-tag { background: #f0f0f0; padding: 1px 8px; border-radius: 10px; font-size: 11px; }
.time { margin-left: auto; color: #999; font-size: 11px; }
.msg-body { font-size: 14px; line-height: 1.6; }
.msg-sources { margin-top: 8px; font-size: 12px; color: #666; }
.src-tag { display: inline-block; background: #f0f0f0; padding: 1px 6px; border-radius: 4px; margin: 2px; font-size: 11px; }
.msg-feedback { margin-top: 8px; font-size: 12px; color: #999; }
.loading { text-align: center; color: #999; padding: 40px; }
</style>
