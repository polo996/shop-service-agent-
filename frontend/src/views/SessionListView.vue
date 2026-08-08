<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api'

interface SessionItem {
  session_uid: string
  title: string
  status: string
  last_message: string
  message_count: number
  created_at: string
  updated_at: string
}

const router = useRouter()
const sessions = ref<SessionItem[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/sessions', { params: { page: page.value, page_size: 20 } })
    sessions.value = data.items || []
    total.value = data.total || 0
  } catch {} finally {
    loading.value = false
  }
}

async function deleteSession(uid: string) {
  if (!confirm('确定删除此会话？')) return
  try {
    await api.delete(`/sessions/${uid}`)
    load()
  } catch {}
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="topbar">
      <button class="back-btn" @click="router.push('/chat')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="15 18 9 12 15 6"/></svg>
        返回
      </button>
      <h1>历史会话</h1>
      <span class="count-badge">{{ total }} 个会话</span>
    </header>

    <div class="list">
      <div v-if="loading" class="state">
        <div class="spinner"></div>
        <span>加载中...</span>
      </div>
      <div v-else-if="sessions.length === 0" class="state empty-state">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#d1d5db" stroke-width="1.5" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
        <p>暂无历史会话</p>
      </div>

      <div
        v-for="s in sessions"
        :key="s.session_uid"
        class="session-card"
        @click="router.push(`/chat/${s.session_uid}`)"
      >
        <div class="card-main">
          <div class="card-left">
            <div class="card-icon">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
            </div>
            <div class="card-info">
              <span class="title">{{ s.title }}</span>
              <span class="preview">{{ s.last_message || '(无消息)' }}</span>
            </div>
          </div>
          <div class="card-right">
            <span class="msg-count">{{ s.message_count }} 条</span>
            <span class="date">{{ s.updated_at?.slice(0, 10) }}</span>
          </div>
        </div>
        <button class="del-btn" @click.stop="deleteSession(s.session_uid)" title="删除">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  max-width: 800px; margin: 0 auto; padding: 24px 16px;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  color: #1e1e2e;
}

.topbar {
  display: flex; align-items: center; gap: 14px; margin-bottom: 24px;
}
.back-btn {
  display: flex; align-items: center; gap: 4px;
  background: #fff; border: 1px solid #e5e7eb; padding: 7px 14px;
  border-radius: 10px; font-size: 13px; cursor: pointer; color: #6b7280;
  transition: all .15s; font-family: inherit;
}
.back-btn:hover { background: #f9fafb; color: #1e1e2e; }
.topbar h1 { font-size: 22px; font-weight: 700; }
.count-badge {
  background: #f3f4f6; color: #6b7280;
  padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 500;
}

.list { display: flex; flex-direction: column; gap: 8px; }

.session-card {
  background: #fff; border-radius: 14px; padding: 16px 18px; cursor: pointer;
  border: 1px solid #f3f4f6;
  display: flex; align-items: center; gap: 12px;
  transition: all .2s;
}
.session-card:hover {
  border-color: #e5e7eb;
  box-shadow: 0 4px 16px rgba(0,0,0,.06);
  transform: translateY(-1px);
}

.card-main { flex: 1; display: flex; align-items: center; justify-content: space-between; gap: 12px; min-width: 0; }
.card-left { display: flex; align-items: center; gap: 12px; min-width: 0; flex: 1; }

.card-icon {
  width: 40px; height: 40px; border-radius: 12px;
  background: #eef2ff; color: #6366f1;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}

.card-info { min-width: 0; }
.title { font-weight: 600; font-size: 14px; display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.preview { font-size: 12px; color: #9ca3af; display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }

.card-right { text-align: right; flex-shrink: 0; }
.msg-count { font-size: 12px; color: #6366f1; font-weight: 500; display: block; }
.date { font-size: 11px; color: #b0b7c3; display: block; margin-top: 2px; }

.del-btn {
  background: none; border: none; color: #d1d5db; cursor: pointer;
  padding: 6px; border-radius: 8px; flex-shrink: 0; transition: all .15s;
}
.del-btn:hover { color: #ef4444; background: #fef2f2; }

/* States */
.state {
  display: flex; flex-direction: column; align-items: center;
  gap: 12px; padding: 60px 20px; color: #9ca3af;
}
.empty-state svg { opacity: .5; }
.empty-state p { font-size: 14px; margin: 0; }

.spinner {
  width: 28px; height: 28px; border: 3px solid #e5e7eb;
  border-top-color: #6366f1; border-radius: 50%; animation: spin .6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
