<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const isRegister = ref(false)
const account = ref('')
const password = ref('')
const nickname = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  if (!account.value.trim() || !password.value) {
    error.value = '请填写完整信息'
    return
  }
  loading.value = true
  try {
    if (isRegister.value) {
      const isPhone = /^1[3-9]\d{9}$/.test(account.value.trim())
      await auth.register(
        isPhone ? account.value.trim() : null,
        isPhone ? null : account.value.trim(),
        password.value,
        nickname.value || '用户',
      )
    } else {
      await auth.login(account.value.trim(), password.value)
    }
    router.push('/chat')
  } catch (e: any) {
    error.value = e.response?.data?.detail || e.message || '操作失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <!-- 装饰背景 -->
    <div class="bg-decor">
      <div class="orb orb-1"></div>
      <div class="orb orb-2"></div>
      <div class="orb orb-3"></div>
    </div>

    <div class="login-card">
      <div class="logo-area">
        <div class="logo-icon">
          <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
            <rect width="40" height="40" rx="12" fill="url(#grad)" />
            <path d="M12 20c0 4.4 3.6 8 8 8s8-3.6 8-8-3.6-8-8-8" stroke="#fff" stroke-width="2.5" stroke-linecap="round" fill="none" />
            <circle cx="20" cy="20" r="3" fill="#fff" />
            <defs>
              <linearGradient id="grad" x1="0" y1="0" x2="40" y2="40">
                <stop stop-color="#6366f1" />
                <stop offset="1" stop-color="#8b5cf6" />
              </linearGradient>
            </defs>
          </svg>
        </div>
        <h1>智能客服</h1>
        <p class="subtitle">AI 驱动的电商客服平台</p>
      </div>

      <div class="form">
        <div class="input-group">
          <svg class="input-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="14" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
          <input
            v-model="account"
            type="text"
            :placeholder="isRegister ? '手机号 或 邮箱' : '手机号 / 邮箱'"
            @keyup.enter="submit"
          />
        </div>

        <div v-if="isRegister" class="input-group">
          <svg class="input-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/></svg>
          <input
            v-model="nickname"
            type="text"
            placeholder="昵称（选填）"
          />
        </div>

        <div class="input-group">
          <svg class="input-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" stroke-width="2" stroke-linecap="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          <input
            v-model="password"
            type="password"
            placeholder="密码"
            @keyup.enter="submit"
          />
        </div>

        <p v-if="error" class="error">{{ error }}</p>

        <button :disabled="loading" @click="submit" class="submit-btn">
          <span v-if="loading" class="spinner"></span>
          {{ loading ? '请稍候...' : (isRegister ? '创建账号' : '登 录') }}
        </button>

        <p class="switch">
          {{ isRegister ? '已有账号？' : '没有账号？' }}
          <a href="#" @click.prevent="isRegister = !isRegister; error = ''">
            {{ isRegister ? '去登录' : '立即注册' }}
          </a>
        </p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f8f9fc;
  position: relative;
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

/* 装饰背景 */
.bg-decor { position: absolute; inset: 0; pointer-events: none; }
.orb {
  position: absolute; border-radius: 50%; filter: blur(80px); opacity: .12;
}
.orb-1 {
  width: 400px; height: 400px;
  background: #6366f1;
  top: -100px; right: -100px;
}
.orb-2 {
  width: 300px; height: 300px;
  background: #8b5cf6;
  bottom: -80px; left: -80px;
}
.orb-3 {
  width: 200px; height: 200px;
  background: #06b6d4;
  top: 50%; left: 50%; transform: translate(-50%, -50%);
}

.login-card {
  background: #fff;
  border-radius: 20px;
  padding: 48px 40px;
  width: 420px;
  box-shadow:
    0 0 0 1px rgba(0,0,0,.04),
    0 4px 24px rgba(0,0,0,.06),
    0 20px 60px rgba(0,0,0,.08);
  position: relative;
  z-index: 1;
}

.logo-area { text-align: center; margin-bottom: 36px; }
.logo-icon { margin-bottom: 16px; display: inline-block; }
h1 {
  font-size: 26px; font-weight: 700; color: #1e1e2e;
  letter-spacing: -.02em; margin-bottom: 4px;
}
.subtitle { font-size: 14px; color: #9ca3af; font-weight: 400; }

.form { display: flex; flex-direction: column; gap: 14px; }

.input-group { position: relative; }
.input-icon {
  position: absolute; left: 14px; top: 50%; transform: translateY(-50%);
  pointer-events: none; z-index: 1;
}
input {
  width: 100%; padding: 12px 14px 12px 42px;
  border: 1.5px solid #e5e7eb; border-radius: 12px;
  font-size: 14px; outline: none; transition: all .2s;
  background: #f9fafb; color: #1e1e2e;
  font-family: inherit; box-sizing: border-box;
}
input:focus {
  border-color: #6366f1; background: #fff;
  box-shadow: 0 0 0 3px rgba(99,102,241,.1);
}
input::placeholder { color: #b0b7c3; }

.submit-btn {
  width: 100%; padding: 13px; background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: #fff; border: none; border-radius: 12px;
  font-size: 15px; font-weight: 600; cursor: pointer;
  transition: all .2s; display: flex; align-items: center; justify-content: center; gap: 8px;
  font-family: inherit; margin-top: 4px;
}
.submit-btn:hover { transform: translateY(-1px); box-shadow: 0 8px 24px rgba(99,102,241,.3); }
.submit-btn:disabled { opacity: .65; cursor: not-allowed; transform: none; box-shadow: none; }

.spinner {
  width: 18px; height: 18px; border: 2px solid rgba(255,255,255,.3);
  border-top-color: #fff; border-radius: 50%; animation: spin .6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.error {
  background: #fef2f2; color: #dc2626; font-size: 13px;
  padding: 10px 14px; border-radius: 10px; text-align: center;
}

.switch { text-align: center; font-size: 14px; color: #9ca3af; margin-top: 4px; }
.switch a { color: #6366f1; text-decoration: none; font-weight: 500; }
.switch a:hover { text-decoration: underline; }
</style>
