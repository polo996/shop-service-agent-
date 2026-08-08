<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api'

interface KB {
  id: number; name: string; description: string;
  document_count: number; created_at: string;
}
interface Doc {
  id: number; knowledge_base_id: number; filename: string;
  file_type: string; file_size: number; status: string;
  chunk_count: number; error_message: string | null; created_at: string;
}

const router = useRouter()
const kbs = ref<KB[]>([])
const selectedKb = ref<KB | null>(null)
const docs = ref<Doc[]>([])
const newKbName = ref('')
const newKbDesc = ref('')
const uploading = ref(false)

async function loadKBs() {
  const { data } = await api.get('/kb')
  kbs.value = data.items || []
}

async function selectKb(kb: KB) {
  selectedKb.value = kb
  const { data } = await api.get(`/kb/${kb.id}/documents`)
  docs.value = data.items || []
}

async function createKb() {
  if (!newKbName.value.trim()) return
  try {
    await api.post('/kb', { name: newKbName.value, description: newKbDesc.value })
    newKbName.value = ''
    newKbDesc.value = ''
    loadKBs()
  } catch (e: any) { alert(e.response?.data?.detail || '创建失败') }
}

async function uploadFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !selectedKb.value) return

  const form = new FormData()
  form.append('file', file)
  uploading.value = true
  try {
    await api.post(`/kb/${selectedKb.value.id}/documents`, form)
    selectKb(selectedKb.value)
  } catch (e: any) { alert(e.response?.data?.detail || '上传失败') }
  finally { uploading.value = false; input.value = '' }
}

async function deleteDoc(docId: number) {
  if (!confirm('删除后向量数据也会清除，确定？') || !selectedKb.value) return
  try {
    await api.delete(`/kb/${selectedKb.value.id}/documents/${docId}`)
    selectKb(selectedKb.value)
  } catch {}
}

function statusLabel(s: string): string {
  return s === 'ready' ? '就绪' : s === 'processing' ? '处理中' : '失败'
}
function statusClass(s: string): string {
  return s === 'ready' ? 'ok' : s === 'processing' ? 'pending' : 'fail'
}
function formatSize(b: number): string {
  return b < 1024 ? `${b}B` : b < 1024*1024 ? `${(b/1024).toFixed(1)}KB` : `${(b/(1024*1024)).toFixed(1)}MB`
}

onMounted(loadKBs)
</script>

<template>
  <div class="page">
    <header class="topbar">
      <button class="back-btn" @click="router.push('/chat')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="15 18 9 12 15 6"/></svg>
        返回
      </button>
      <h1>知识库管理</h1>
    </header>

    <!-- 创建知识库 -->
    <div class="create-kb">
      <input v-model="newKbName" placeholder="知识库名称" @keyup.enter="createKb" />
      <input v-model="newKbDesc" placeholder="描述（选填）" @keyup.enter="createKb" />
      <button @click="createKb">创建</button>
    </div>

    <!-- 知识库列表 -->
    <div class="kb-grid">
      <div
        v-for="kb in kbs" :key="kb.id"
        :class="['kb-card', { active: selectedKb?.id === kb.id }]"
        @click="selectKb(kb)"
      >
        <div class="kb-icon">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
        </div>
        <div class="kb-info">
          <div class="kb-name">{{ kb.name }}</div>
          <div class="kb-desc">{{ kb.description || '无描述' }}</div>
        </div>
        <div class="kb-badge">{{ kb.document_count }}</div>
      </div>
      <div v-if="kbs.length === 0" class="empty-hint">尚未创建知识库</div>
    </div>

    <!-- 文档列表 -->
    <div v-if="selectedKb" class="doc-section">
      <div class="doc-header">
        <h2>{{ selectedKb.name }} <span class="doc-count">{{ docs.length }} 篇文档</span></h2>
        <label class="upload-btn" :class="{ disabled: uploading }">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
          {{ uploading ? '上传中...' : '上传文档' }}
          <input type="file" accept=".txt,.md,.pdf" hidden @change="uploadFile" :disabled="uploading" />
        </label>
      </div>
      <p class="doc-hint">支持 .txt / .md / .pdf，最大 20MB</p>

      <div class="doc-list">
        <div v-if="docs.length === 0" class="empty-hint">暂无文档，请上传</div>
        <div v-for="doc in docs" :key="doc.id" class="doc-item">
          <div class="doc-icon">
            <template v-if="doc.file_type === 'pdf'">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#f43f5e" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
            </template>
            <template v-else-if="doc.file_type === 'md'">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            </template>
            <template v-else>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            </template>
          </div>
          <div class="doc-info">
            <div class="doc-name">{{ doc.filename }}</div>
            <div class="doc-meta">
              <span :class="['status-dot', statusClass(doc.status)]"></span>
              {{ statusLabel(doc.status) }}
              <span class="sep">·</span>
              {{ formatSize(doc.file_size) }}
              <span class="sep">·</span>
              {{ doc.chunk_count }} 切片
              <span class="sep">·</span>
              {{ doc.created_at?.slice(0, 10) }}
            </div>
            <div v-if="doc.error_message" class="doc-error">{{ doc.error_message }}</div>
          </div>
          <button class="del-btn" @click="deleteDoc(doc.id)" title="删除">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  max-width: 900px; margin: 0 auto; padding: 24px 16px;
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

/* Create KB */
.create-kb { display: flex; gap: 8px; margin-bottom: 20px; }
.create-kb input {
  flex: 1; padding: 10px 14px; border: 1.5px solid #e5e7eb; border-radius: 12px;
  font-size: 13px; outline: none; background: #f9fafb; font-family: inherit;
  transition: all .2s;
}
.create-kb input:focus { border-color: #6366f1; background: #fff; box-shadow: 0 0 0 3px rgba(99,102,241,.08); }
.create-kb button {
  background: #6366f1; color: #fff; border: none; padding: 10px 20px;
  border-radius: 12px; font-size: 14px; font-weight: 500; cursor: pointer;
  transition: all .15s; font-family: inherit; white-space: nowrap;
}
.create-kb button:hover { background: #4f46e5; }

/* KB Grid */
.kb-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 10px; margin-bottom: 28px;
}
.kb-card {
  background: #fff; border-radius: 14px; padding: 16px; cursor: pointer;
  border: 1.5px solid #f3f4f6; display: flex; align-items: center; gap: 14px;
  transition: all .2s;
}
.kb-card:hover { border-color: #e5e7eb; box-shadow: 0 4px 16px rgba(0,0,0,.05); transform: translateY(-1px); }
.kb-card.active { border-color: #6366f1; box-shadow: 0 0 0 3px rgba(99,102,241,.08); }

.kb-icon {
  width: 42px; height: 42px; border-radius: 12px;
  background: #eef2ff; color: #6366f1;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.kb-info { min-width: 0; flex: 1; }
.kb-name { font-weight: 600; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-desc { font-size: 12px; color: #9ca3af; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }
.kb-badge {
  background: #f3f4f6; color: #6b7280; font-size: 12px; font-weight: 600;
  padding: 4px 10px; border-radius: 20px; flex-shrink: 0;
}

/* Doc Section */
.doc-section {
  background: #fff; border-radius: 16px; padding: 22px; border: 1px solid #f3f4f6;
}
.doc-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.doc-header h2 { font-size: 16px; font-weight: 600; }
.doc-count { font-weight: 400; font-size: 13px; color: #9ca3af; margin-left: 6px; }
.doc-hint { font-size: 12px; color: #b0b7c3; margin-bottom: 16px; }

.upload-btn {
  display: flex; align-items: center; gap: 6px;
  background: #10b981; color: #fff; padding: 8px 16px;
  border-radius: 10px; font-size: 13px; font-weight: 500; cursor: pointer;
  transition: all .15s; font-family: inherit;
}
.upload-btn:hover { background: #059669; }
.upload-btn.disabled { opacity: .5; cursor: not-allowed; }

.doc-list { display: flex; flex-direction: column; gap: 6px; }
.doc-item {
  display: flex; align-items: center; gap: 14px;
  padding: 14px; background: #f9fafb; border-radius: 12px;
  transition: all .15s;
}
.doc-item:hover { background: #f3f4f6; }
.doc-icon { flex-shrink: 0; }
.doc-info { flex: 1; min-width: 0; }
.doc-name { font-size: 14px; font-weight: 500; }
.doc-meta { font-size: 12px; color: #9ca3af; display: flex; align-items: center; gap: 4px; margin-top: 2px; }
.sep { color: #d1d5db; }
.status-dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
.status-dot.ok { background: #10b981; }
.status-dot.pending { background: #f59e0b; animation: pulse 1.5s infinite; }
.status-dot.fail { background: #f43f5e; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .4; } }

.doc-error { font-size: 11px; color: #f43f5e; margin-top: 2px; }

.del-btn {
  background: none; border: none; color: #d1d5db; cursor: pointer;
  padding: 6px; border-radius: 8px; flex-shrink: 0; transition: all .15s;
}
.del-btn:hover { color: #f43f5e; background: #fef2f2; }

.empty-hint { text-align: center; color: #9ca3af; font-size: 14px; padding: 40px 20px; }
</style>
