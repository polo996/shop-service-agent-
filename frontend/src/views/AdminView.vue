<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
import api from '@/api'

use([CanvasRenderer, LineChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const router = useRouter()
const stats = ref<any>(null)
const days = ref(7)

async function loadStats() {
  try {
    const { data } = await api.get('/admin/stats', { params: { days: days.value } })
    stats.value = data
  } catch {}
}

onMounted(loadStats)

const lineOption = computed(() => ({
  tooltip: {
    trigger: 'axis',
    backgroundColor: '#fff',
    borderColor: '#e5e7eb',
    borderWidth: 1,
    textStyle: { color: '#1e1e2e', fontSize: 13 },
    boxShadow: '0 4px 16px rgba(0,0,0,.08)',
  },
  legend: {
    data: ['提问数', '点赞', '点踩'],
    bottom: 0,
    textStyle: { color: '#6b7280', fontSize: 12 },
    itemWidth: 8,
    itemHeight: 8,
    itemGap: 20,
  },
  grid: { left: '2%', right: '3%', top: '8%', bottom: '12%', containLabel: true },
  xAxis: {
    type: 'category',
    data: stats.value?.daily_stats?.map((d: any) => d.date) || [],
    axisLine: { lineStyle: { color: '#e5e7eb' } },
    axisTick: { show: false },
    axisLabel: { color: '#9ca3af', fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: '#f3f4f6', type: 'dashed' } },
    axisLabel: { color: '#9ca3af', fontSize: 11 },
  },
  series: [
    {
      name: '提问数', type: 'line',
      data: stats.value?.daily_stats?.map((d: any) => d.total_questions) || [],
      smooth: true, symbol: 'circle', symbolSize: 6,
      lineStyle: { color: '#6366f1', width: 2.5 },
      itemStyle: { color: '#6366f1' },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [{ offset: 0, color: 'rgba(99,102,241,.12)' }, { offset: 1, color: 'rgba(99,102,241,0)' }] } },
    },
    {
      name: '点赞', type: 'line',
      data: stats.value?.daily_stats?.map((d: any) => d.like_count) || [],
      smooth: true, symbol: 'circle', symbolSize: 6,
      lineStyle: { color: '#10b981', width: 2.5 },
      itemStyle: { color: '#10b981' },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [{ offset: 0, color: 'rgba(16,185,129,.12)' }, { offset: 1, color: 'rgba(16,185,129,0)' }] } },
    },
    {
      name: '点踩', type: 'line',
      data: stats.value?.daily_stats?.map((d: any) => d.dislike_count) || [],
      smooth: true, symbol: 'circle', symbolSize: 6,
      lineStyle: { color: '#f43f5e', width: 2.5 },
      itemStyle: { color: '#f43f5e' },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [{ offset: 0, color: 'rgba(244,63,94,.1)' }, { offset: 1, color: 'rgba(244,63,94,0)' }] } },
    },
  ],
}))
</script>

<template>
  <div class="page">
    <header class="topbar">
      <button class="back-btn" @click="router.push('/chat')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="15 18 9 12 15 6"/></svg>
        返回
      </button>
      <h1>管理后台</h1>
    </header>

    <!-- 统计卡片 -->
    <div class="stat-grid">
      <div class="stat-card users">
        <div class="stat-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/></svg>
        </div>
        <div class="stat-body">
          <span class="stat-num">{{ stats?.total_users || 0 }}</span>
          <span class="stat-label">注册用户</span>
        </div>
      </div>
      <div class="stat-card sessions">
        <div class="stat-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        </div>
        <div class="stat-body">
          <span class="stat-num">{{ stats?.total_sessions || 0 }}</span>
          <span class="stat-label">会话总数</span>
        </div>
      </div>
      <div class="stat-card messages">
        <div class="stat-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
        </div>
        <div class="stat-body">
          <span class="stat-num">{{ stats?.total_messages || 0 }}</span>
          <span class="stat-label">消息总数</span>
        </div>
      </div>
      <div class="stat-card likes">
        <div class="stat-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/></svg>
        </div>
        <div class="stat-body">
          <span class="stat-num">{{ stats?.feedback_like_count || 0 }}</span>
          <span class="stat-label">用户点赞</span>
        </div>
      </div>
      <div class="stat-card dislikes">
        <div class="stat-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"/></svg>
        </div>
        <div class="stat-body">
          <span class="stat-num">{{ stats?.feedback_dislike_count || 0 }}</span>
          <span class="stat-label">用户点踩</span>
        </div>
      </div>
    </div>

    <!-- 趋势图 -->
    <div class="chart-card">
      <div class="chart-header">
        <h2>日均问答趋势</h2>
        <select v-model.number="days" @change="loadStats">
          <option :value="7">最近 7 天</option>
          <option :value="30">最近 30 天</option>
          <option :value="90">最近 90 天</option>
        </select>
      </div>
      <VChart :option="lineOption" style="height: 380px" autoresize />
    </div>
  </div>
</template>

<style scoped>
.page {
  max-width: 1060px; margin: 0 auto; padding: 24px 16px;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  color: #1e1e2e;
}

.topbar {
  display: flex; align-items: center; gap: 14px; margin-bottom: 28px;
}
.back-btn {
  display: flex; align-items: center; gap: 4px;
  background: #fff; border: 1px solid #e5e7eb; padding: 7px 14px;
  border-radius: 10px; font-size: 13px; cursor: pointer; color: #6b7280;
  transition: all .15s; font-family: inherit;
}
.back-btn:hover { background: #f9fafb; color: #1e1e2e; }
.topbar h1 { font-size: 22px; font-weight: 700; }

/* Stat Cards */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px; margin-bottom: 24px;
}
.stat-card {
  background: #fff; border-radius: 16px; padding: 22px 18px;
  border: 1px solid #f3f4f6;
  display: flex; align-items: flex-start; gap: 14px;
  transition: all .2s;
}
.stat-card:hover {
  box-shadow: 0 8px 24px rgba(0,0,0,.06);
  transform: translateY(-2px);
}
.stat-icon {
  width: 44px; height: 44px; border-radius: 14px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.users .stat-icon { background: #eef2ff; color: #6366f1; }
.sessions .stat-icon { background: #ecfdf5; color: #10b981; }
.messages .stat-icon { background: #fffbeb; color: #f59e0b; }
.likes .stat-icon { background: #eff6ff; color: #3b82f6; }
.dislikes .stat-icon { background: #fef2f2; color: #f43f5e; }

.stat-num { font-size: 28px; font-weight: 700; color: #1e1e2e; display: block; line-height: 1.1; }
.stat-label { font-size: 12px; color: #9ca3af; margin-top: 3px; display: block; }

/* Chart */
.chart-card {
  background: #fff; border-radius: 16px; padding: 22px;
  border: 1px solid #f3f4f6;
}
.chart-header {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 8px;
}
.chart-header h2 { font-size: 16px; font-weight: 600; }
.chart-header select {
  padding: 6px 12px; border: 1px solid #e5e7eb; border-radius: 10px;
  font-size: 13px; outline: none; color: #6b7280; background: #f9fafb;
  cursor: pointer; font-family: inherit;
}

@media (max-width: 768px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
