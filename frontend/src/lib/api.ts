import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

class ApiClient {
  private client: AxiosInstance

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000,
    })

    // Request interceptor
    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        // Add auth token if available
        const token = localStorage.getItem('auth_token')
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`
        }
        return config
      },
      (error) => Promise.reject(error)
    )

    // Response interceptor
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        if (error.response?.status === 401) {
          // Handle unauthorized
          localStorage.removeItem('auth_token')
          window.location.href = '/login'
        }
        return Promise.reject(error)
      }
    )
  }

  // Dashboard
  async getDashboardSummary() {
    const { data } = await this.client.get('/dashboard/summary')
    return data
  }

  async getEquityCurve(accountId: number, days: number = 30) {
    const { data } = await this.client.get(`/dashboard/equity-curve/${accountId}`, {
      params: { days }
    })
    return data
  }

  // Instruments
  async getInstruments(params?: { asset_class?: string; exchange?: string; active_only?: boolean }) {
    const { data } = await this.client.get('/instruments', { params })
    return data
  }

  async getInstrument(symbol: string) {
    const { data } = await this.client.get(`/instruments/${symbol}`)
    return data
  }

  async getOhlcv(symbol: string, params?: { timeframe?: string; start_date?: string; end_date?: string; limit?: number }) {
    const { data } = await this.client.get(`/instruments/${symbol}/ohlcv`, { params })
    return data
  }

  async createInstrument(instrument: any) {
    const { data } = await this.client.post('/instruments', instrument)
    return data
  }

  // Data Ingestion
  async downloadData(request: any) {
    const { data } = await this.client.post('/data/download', request)
    return data
  }

  async importCsv(request: any) {
    const { data } = await this.client.post('/data/import-csv', request)
    return data
  }

  async getDataSources() {
    const { data } = await this.client.get('/data/sources')
    return data
  }

  async checkDataQuality(symbol: string, params?: { timeframe?: string; start_date?: string; end_date?: string }) {
    const { data } = await this.client.get(`/data/quality/${symbol}`, { params })
    return data
  }

  // Accounts
  async createAccount(account: any) {
    const { data } = await this.client.post('/accounts', account)
    return data
  }

  async getAccounts() {
    const { data } = await this.client.get('/accounts')
    return data
  }

  async getAccount(accountId: number) {
    const { data } = await this.client.get(`/accounts/${accountId}`)
    return data
  }

  async placeOrder(accountId: number, order: any) {
    const { data } = await this.client.post(`/accounts/${accountId}/orders`, order)
    return data
  }

  async cancelOrder(orderId: number) {
    const { data } = await this.client.delete(`/orders/${orderId}`)
    return data
  }

  async closePosition(positionId: number) {
    const { data } = await this.client.post(`/positions/${positionId}/close`)
    return data
  }

  // Strategies
  async getStrategies(status?: string) {
    const { data } = await this.client.get('/strategies', { params: { status } })
    return data
  }

  async createStrategy(strategy: any) {
    const { data } = await this.client.post('/strategies', strategy)
    return data
  }

  async getStrategyRegistry() {
    const { data } = await this.client.get('/strategies/registry')
    return data
  }

  // Backtesting
  async createBacktest(backtest: any) {
    const { data } = await this.client.post('/backtests', backtest)
    return data
  }

  async runBacktest(backtestId: number) {
    const { data } = await this.client.post(`/backtests/${backtestId}/run`)
    return data
  }

  async getBacktest(backtestId: number) {
    const { data } = await this.client.get(`/backtests/${backtestId}`)
    return data
  }

  async getBacktests() {
    const { data } = await this.client.get('/backtests')
    return data
  }

  // Agents
  async getAgents() {
    const { data } = await this.client.get('/agents')
    return data
  }

  async startAgent(agentId: string) {
    const { data } = await this.client.post(`/agents/${agentId}/start`)
    return data
  }

  async stopAgent(agentId: string) {
    const { data } = await this.client.post(`/agents/${agentId}/stop`)
    return data
  }

  async pauseAgent(agentId: string) {
    const { data } = await this.client.post(`/agents/${agentId}/pause`)
    return data
  }

  async resumeAgent(agentId: string) {
    const { data } = await this.client.post(`/agents/${agentId}/resume`)
    return data
  }

  // Risk
  async getRiskRules() {
    const { data } = await this.client.get('/risk/rules')
    return data
  }

  async createRiskRule(rule: any) {
    const { data } = await this.client.post('/risk/rules', rule)
    return data
  }

  async getRiskViolations(resolved?: boolean) {
    const { data } = await this.client.get('/risk/violations', { params: { resolved } })
    return data
  }

  async activateKillSwitch(reason: string) {
    const { data } = await this.client.post('/risk/kill-switch/activate', { reason })
    return data
  }

  async resetKillSwitch() {
    const { data } = await this.client.post('/risk/kill-switch/reset')
    return data
  }

  // Health
  async healthCheck() {
    const { data } = await this.client.get('/health')
    return data
  }
}

export const api = new ApiClient()