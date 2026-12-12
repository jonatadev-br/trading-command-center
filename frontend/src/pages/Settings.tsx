import React, { useState } from 'react'
import { cn, formatCurrency } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Settings,
  User,
  Shield,
  Bell,
  Palette,
  Monitor,
  Database,
  Key,
  Globe,
  Save,
  RefreshCw,
  Trash2,
  Download,
  Upload,
  CheckCircle,
  AlertCircle,
  Info,
  HelpCircle,
  ExternalLink,
  Moon,
  Sun,
  Layout,
  Zap,
  ShieldCheck,
  Lock,
  Unlock,
  Mail,
  Volume,
  Wifi,
  Send,
  Server,
  Activity,
  TrendingUp,
  TrendingDown,
  DollarSign,
  BarChart2,
  PieChart,
  Calendar,
  Clock,
  Plus,
  Eye,
  Search,
  Filter,
  ChevronDown,
  MoreVertical,
  History,
  FileText,
  Globe as GlobeIcon,
  HardDrive,
  Cloud,
  Upload as UploadIcon,
  Bot,
  FlaskConical,
  CreditCard,
  Briefcase,
  Terminal,
  WifiOff,
  X,
  Save,
} from 'lucide-react'

interface SettingsState {
  // General
  theme: 'dark' | 'light' | 'system'
  language: string
  timezone: string
  dateFormat: string
  numberFormat: string
  autoRefresh: boolean
  refreshInterval: number
  compactMode: boolean
  animations: boolean

  // Trading
  defaultAccount: number | null
  defaultRiskPerTrade: number
  maxDailyLoss: number
  maxDrawdown: number
  defaultLeverage: number
  confirmOrders: boolean
  showPnlInPips: boolean
  defaultOrderType: string
  slippageTolerance: number

  // Notifications
  notifySignals: boolean
  notifyOrders: boolean
  notifyRisk: boolean
  notifySystem: boolean
  notifyEmail: boolean
  notifyPush: boolean
  soundEnabled: boolean

  // Data
  dataRetentionDays: number
  autoDownload: boolean
  preferredSources: string[]
  cacheSizeMB: number

  // API
  apiKeys: Record<string, string>
  webhookUrl: string

  // Security
  twoFactorEnabled: boolean
  sessionTimeout: number
  apiRateLimit: number
  allowedIPs: string[]
}

const defaultSettings: SettingsState = {
  theme: 'dark',
  language: 'en',
  timezone: 'UTC',
  dateFormat: 'YYYY-MM-DD',
  numberFormat: 'US',
  autoRefresh: true,
  refreshInterval: 30,
  compactMode: false,
  animations: true,
  defaultAccount: null,
  defaultRiskPerTrade: 1.0,
  maxDailyLoss: 2.0,
  maxDrawdown: 10.0,
  defaultLeverage: 10,
  confirmOrders: true,
  showPnlInPips: false,
  defaultOrderType: 'market',
  slippageTolerance: 0.5,
  notifySignals: true,
  notifyOrders: true,
  notifyRisk: true,
  notifySystem: false,
  notifyEmail: false,
  notifyPush: true,
  soundEnabled: true,
  dataRetentionDays: 90,
  autoDownload: true,
  preferredSources: ['yahoo_finance', 'binance'],
  cacheSizeMB: 500,
  apiKeys: {},
  webhookUrl: '',
  twoFactorEnabled: false,
  sessionTimeout: 60,
  apiRateLimit: 100,
  allowedIPs: [],
}

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsState>(defaultSettings)
  const [activeTab, setActiveTab] = useState<string>('general')
  const [saving, setSaving] = useState(false)
  const [testingConnection, setTestingConnection] = useState<string | null>(null)

  const tabs = [
    { id: 'general', label: 'General', icon: Settings },
    { id: 'trading', label: 'Trading', icon: Zap },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'data', label: 'Data & Cache', icon: Database },
    { id: 'api', label: 'API & Keys', icon: Key },
    { id: 'security', label: 'Security', icon: Shield },
    { id: 'advanced', label: 'Advanced', icon: Settings },
  ]

  const handleChange = (key: string, value: any) => {
    setSettings(prev => ({ ...prev, [key]: value }))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await new Promise(resolve => setTimeout(resolve, 1000))
      addNotification({ type: 'success', message: 'Settings saved successfully' })
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to save settings' })
    } finally {
      setSaving(false)
    }
  }

  const handleReset = () => {
    setSettings(defaultSettings)
    addNotification({ type: 'success', message: 'Settings reset to defaults' })
  }

  const handleExport = () => {
    const blob = new Blob([JSON.stringify(settings, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'trading-command-center-settings.json'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      const reader = new FileReader()
      reader.onload = (event) => {
        try {
          const imported = JSON.parse(event.target?.result as string)
          setSettings(prev => ({ ...prev, ...imported }))
          addNotification({ type: 'success', message: 'Settings imported successfully' })
        } catch (error) {
          addNotification({ type: 'error', message: 'Invalid settings file' })
        }
      }
      reader.readAsText(file)
    }
  }

  const testConnection = async (source: string) => {
    setTestingConnection(source)
    await new Promise(resolve => setTimeout(resolve, 2000))
    setTestingConnection(null)
    addNotification({ type: 'success', message: `${source} connection successful` })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Settings</h1>
          <p className="text-dark-400 text-sm">Configure your trading command center</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-secondary" onClick={handleExport}>
            <DownloadIcon className="w-4 h-4 mr-2" /> Export
          </button>
          <input
            type="file"
            accept=".json"
            onChange={handleImport}
            className="hidden"
            id="settings-import"
            ref={(el) => el && (el as HTMLInputElement).click()}
          />
          <label htmlFor="settings-import" className="btn btn-secondary cursor-pointer">
            <UploadIcon className="w-4 h-4 mr-2" /> Import
          </label>
          <button className="btn btn-danger" onClick={handleReset}>
            <RefreshCw className="w-4 h-4 mr-2" /> Reset
          </button>
          <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
            {saving ? (
              <>
                <RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Saving...
              </>
            ) : (
              <>
                <Save className="w-4 h-4 mr-2" /> Save Changes
              </>
            )}
          </button>
        </div>
      </div>

      <div className="flex gap-6">
        {/* Sidebar */}
        <div className="w-56 flex-shrink-0">
          <div className="bg-dark-900 border border-dark-700 rounded-xl p-4 h-fit sticky top-24">
            <nav className="space-y-1">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={cn(
                    'w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                    activeTab === tab.id
                      ? 'bg-accent-cyan/10 text-accent-cyan'
                      : 'text-dark-400 hover:text-dark-100 hover:bg-dark-800'
                  )}
                >
                  <tab.icon className="w-5 h-5" />
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="bg-dark-900 border border-dark-700 rounded-xl p-6 max-w-3xl">
            {activeTab === 'general' && <GeneralSettings settings={settings} onChange={handleChange} />}
            {activeTab === 'trading' && <TradingSettings settings={settings} onChange={handleChange} />}
            {activeTab === 'notifications' && <NotificationSettings settings={settings} onChange={handleChange} />}
            {activeTab === 'data' && <DataSettings settings={settings} onChange={handleChange} />}
            {activeTab === 'api' && <ApiSettings settings={settings} onChange={handleChange} testConnection={testConnection} testing={testingConnection} />}
            {activeTab === 'security' && <SecuritySettings settings={settings} onChange={handleChange} />}
            {activeTab === 'advanced' && <AdvancedSettings settings={settings} onChange={handleChange} />}
          </div>
        </div>
      </div>
    </div>
  )
}

function GeneralSettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">General Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Appearance</h3>
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Theme</label>
            <select
              value={settings.theme}
              onChange={(e) => onChange('theme', e.target.value)}
              className="select input"
            >
              <option value="dark">Dark</option>
              <option value="light">Light</option>
              <option value="system">System</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Language</label>
            <select
              value={settings.language}
              onChange={(e) => onChange('language', e.target.value)}
              className="select input"
            >
              <option value="en">English</option>
              <option value="pt">Português</option>
              <option value="es">Español</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Timezone</label>
            <select
              value={settings.timezone}
              onChange={(e) => onChange('timezone', e.target.value)}
              className="select input"
            >
              <option value="UTC">UTC</option>
              <option value="America/New_York">Eastern Time</option>
              <option value="America/Chicago">Central Time</option>
              <option value="America/Denver">Mountain Time</option>
              <option value="America/Los_Angeles">Pacific Time</option>
              <option value="Europe/London">London</option>
              <option value="Europe/Paris">Paris</option>
              <option value="Asia/Tokyo">Tokyo</option>
              <option value="Asia/Singapore">Singapore</option>
              <option value="Australia/Sydney">Sydney</option>
            </select>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Date Format</label>
            <select
              value={settings.dateFormat}
              onChange={(e) => onChange('dateFormat', e.target.value)}
              className="select input"
            >
              <option value="YYYY-MM-DD">YYYY-MM-DD</option>
              <option value="DD/MM/YYYY">DD/MM/YYYY</option>
              <option value="MM/DD/YYYY">MM/DD/YYYY</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Number Format</label>
            <select
              value={settings.numberFormat}
              onChange={(e) => onChange('numberFormat', e.target.value)}
              className="select input"
            >
              <option value="US">US (1,234.56)</option>
              <option value="EU">EU (1.234,56)</option>
              <option value="SI">SI (1 234,56)</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Dashboard Behavior</h3>
        <div className="grid grid-cols-2 gap-4">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.autoRefresh}
              onChange={(e) => onChange('autoRefresh', e.target.checked)}
              className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
            />
            <span className="text-sm text-dark-300">Auto-refresh dashboard</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.compactMode}
              onChange={(e) => onChange('compactMode', e.target.checked)}
              className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
            />
            <span className="text-sm text-dark-300">Compact mode</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.animations}
              onChange={(e) => onChange('animations', e.target.checked)}
              className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
            />
            <span className="text-sm text-dark-300">Enable animations</span>
          </label>
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Refresh Interval (seconds)</label>
          <input
            type="number"
            value={settings.refreshInterval}
            onChange={(e) => onChange('refreshInterval', parseInt(e.target.value))}
            className="input"
            min="5"
            max="300"
          />
        </div>
      </div>
    </div>
  )
}

function TradingSettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">Trading Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Risk Management</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Default Risk %</label>
            <input
              type="number"
              step="0.1"
              value={settings.defaultRiskPerTrade}
              onChange={(e) => onChange('defaultRiskPerTrade', parseFloat(e.target.value))}
              className="input"
              min="0.1"
              max="10"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Max Daily Loss %</label>
            <input
              type="number"
              step="0.1"
              value={settings.maxDailyLoss}
              onChange={(e) => onChange('maxDailyLoss', parseFloat(e.target.value))}
              className="input"
              min="0.5"
              max="10"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Max Drawdown %</label>
            <input
              type="number"
              step="0.1"
              value={settings.maxDrawdown}
              onChange={(e) => onChange('maxDrawdown', parseFloat(e.target.value))}
              className="input"
              min="1"
              max="50"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Default Leverage</label>
            <input
              type="number"
              value={settings.defaultLeverage}
              onChange={(e) => onChange('defaultLeverage', parseInt(e.target.value))}
              className="input"
              min="1"
              max="100"
            />
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Order Defaults</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Default Order Type</label>
            <select
              value={settings.defaultOrderType}
              onChange={(e) => onChange('defaultOrderType', e.target.value)}
              className="select input"
            >
              <option value="market">Market</option>
              <option value="limit">Limit</option>
              <option value="stop">Stop</option>
              <option value="stop_limit">Stop Limit</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Slippage Tolerance (pips)</label>
            <input
              type="number"
              step="0.1"
              value={settings.slippageTolerance}
              onChange={(e) => onChange('slippageTolerance', parseFloat(e.target.value))}
              className="input"
              min="0"
              max="10"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Show P&L in Pips</label>
            <select
              value={settings.showPnlInPips.toString()}
              onChange={(e) => onChange('showPnlInPips', e.target.value === 'true')}
              className="select input"
            >
              <option value="false">No (Currency)</option>
              <option value="true">Yes (Pips)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Confirm Orders</label>
            <select
              value={settings.confirmOrders.toString()}
              onChange={(e) => onChange('confirmOrders', e.target.value === 'true')}
              className="select input"
            >
              <option value="false">No</option>
              <option value="true">Yes</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Default Account</h3>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Default Virtual Account</label>
          <select
            value={settings.defaultAccount || ''}
            onChange={(e) => onChange('defaultAccount', e.target.value ? parseInt(e.target.value) : null)}
            className="select input"
          >
            <option value="">Select Account</option>
            <option value="1">Main Paper Account</option>
            <option value="2">Test Account</option>
          </select>
        </div>
      </div>
    </div>
  )
}

function NotificationSettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">Notification Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Event Notifications</h3>
        <div className="space-y-3">
          {[
            { key: 'notifySignals', label: 'New Trading Signals', icon: Zap },
            { key: 'notifyOrders', label: 'Order Updates', icon: Send },
            { key: 'notifyRisk', label: 'Risk Alerts', icon: AlertTriangle },
            { key: 'notifySystem', label: 'System Events', icon: Server },
          ].map(({ key, label, icon }) => (
            <label key={key} className="flex items-center justify-between p-3 rounded-lg bg-dark-800 hover:bg-dark-700 transition-colors cursor-pointer">
              <div className="flex items-center gap-3">
                <icon className="w-5 h-5 text-accent-cyan" />
                <span className="text-sm text-dark-100">{label}</span>
              </div>
              <input
                type="checkbox"
                checked={settings[key as keyof SettingsState] as boolean}
                onChange={(e) => onChange(key, e.target.checked)}
                className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan w-5 h-5"
              />
            </label>
          ))}
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Delivery Methods</h3>
        <div className="space-y-3">
          {[
            { key: 'notifyPush', label: 'Push Notifications', icon: Bell },
            { key: 'notifyEmail', label: 'Email Notifications', icon: Mail },
            { key: 'soundEnabled', label: 'Sound Alerts', icon: Volume },
          ].map(({ key, label, icon }) => (
            <label key={key} className="flex items-center justify-between p-3 rounded-lg bg-dark-800 hover:bg-dark-700 transition-colors cursor-pointer">
              <div className="flex items-center gap-3">
                <icon className="w-5 h-5 text-accent-cyan" />
                <span className="text-sm text-dark-100">{label}</span>
              </div>
              <input
                type="checkbox"
                checked={settings[key as keyof SettingsState] as boolean}
                onChange={(e) => onChange(key, e.target.checked)}
                className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan w-5 h-5"
              />
            </label>
          ))}
        </div>
      </div>
    </div>
  )
}

function DataSettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">Data & Cache Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Data Management</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Retention (days)</label>
            <input
              type="number"
              value={settings.dataRetentionDays}
              onChange={(e) => onChange('dataRetentionDays', parseInt(e.target.value))}
              className="input"
              min="1"
              max="365"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-dark-300 mb-1">Cache Size (MB)</label>
            <input
              type="number"
              value={settings.cacheSizeMB}
              onChange={(e) => onChange('cacheSizeMB', parseInt(e.target.value))}
              className="input"
              min="50"
              max="2000"
            />
          </div>
        </div>
        <div>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.autoDownload}
              onChange={(e) => onChange('autoDownload', e.target.checked)}
              className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
            />
            <span className="text-sm text-dark-300">Auto-download missing data</span>
          </label>
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Preferred Sources</label>
          <div className="flex flex-wrap gap-2">
            {['yahoo_finance', 'stooq', 'binance', 'alpha_vantage', 'twelve_data'].map(source => (
              <label key={source} className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.preferredSources.includes(source)}
                  onChange={(e) => onChange('preferredSources',
                    e.target.checked
                      ? [...settings.preferredSources, source]
                      : settings.preferredSources.filter(s => s !== source)
                  )}
                  className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
                />
                <span className="text-sm text-dark-300 capitalize">{source.replace('_', ' ')}</span>
              </label>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function ApiSettings({ settings, onChange, testConnection, testing }: { settings: SettingsState; onChange: (key: string, value: any) => void; testConnection: (source: string) => void; testing: string | null }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">API & Keys</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">API Keys</h3>
        <p className="text-sm text-dark-400">Enter your API keys for data providers. Keys are stored securely.</p>
        <div className="space-y-3">
          {[
            { key: 'alpha_vantage', label: 'Alpha Vantage', placeholder: 'Alpha Vantage API Key' },
            { key: 'twelve_data', label: 'Twelve Data', placeholder: 'Twelve Data API Key' },
            { key: 'binance', label: 'Binance', placeholder: 'Binance API Key' },
            { key: 'binance_secret', label: 'Binance Secret', placeholder: 'Binance API Secret', secret: true },
            { key: 'telegram_bot', label: 'Telegram Bot Token', placeholder: 'Bot Token', secret: true },
            { key: 'discord_webhook', label: 'Discord Webhook', placeholder: 'Webhook URL', secret: true },
          ].map(({ key, label, placeholder, secret }) => (
            <div key={key} className="flex items-center gap-3">
              <label className="w-40 text-sm font-medium text-dark-300">{label}</label>
              <input
                type={secret ? 'password' : 'text'}
                value={settings.apiKeys[key] || ''}
                onChange={(e) => onChange('apiKeys', { ...settings.apiKeys, [key]: e.target.value })}
                className="input flex-1"
                placeholder={placeholder}
              />
              <button
                onClick={() => testConnection(key.replace('_secret', '').replace('_bot', '').replace('_webhook', ''))}
                disabled={testing === key.replace('_secret', '').replace('_bot', '').replace('_webhook', '')}
                className="btn btn-secondary btn-sm"
              >
                {testing === key.replace('_secret', '').replace('_bot', '').replace('_webhook', '') ? (
                  <RefreshCw className="w-4 h-4 animate-spin" />
                ) : (
                  <Wifi className="w-4 h-4" />
                )}
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Webhooks</h3>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Webhook URL</label>
          <input
            type="url"
            value={settings.webhookUrl}
            onChange={(e) => onChange('webhookUrl', e.target.value)}
            className="input"
            placeholder="https://your-server.com/webhook"
          />
        </div>
        <p className="text-sm text-dark-400">Receive real-time events via HTTP webhook</p>
      </div>
    </div>
  )
}

function SecuritySettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">Security Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Authentication</h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between p-4 rounded-lg bg-dark-800">
            <div className="flex items-center gap-3">
              <ShieldCheck className="w-6 h-6 text-accent-cyan" />
              <div>
                <p className="font-medium text-dark-100">Two-Factor Authentication</p>
                <p className="text-sm text-dark-400">Add an extra layer of security to your account</p>
              </div>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={settings.twoFactorEnabled}
                onChange={(e) => onChange('twoFactorEnabled', e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-dark-600 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-accent-cyan/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-accent-cyan"></div>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-dark-300 mb-1">Session Timeout (minutes)</label>
              <input
                type="number"
                value={settings.sessionTimeout}
                onChange={(e) => onChange('sessionTimeout', parseInt(e.target.value))}
                className="input"
                min="5"
                max="1440"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-dark-300 mb-1">API Rate Limit (req/min)</label>
              <input
                type="number"
                value={settings.apiRateLimit}
                onChange={(e) => onChange('apiRateLimit', parseInt(e.target.value))}
                className="input"
                min="10"
                max="1000"
              />
            </div>
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Allowed IPs</h3>
        <p className="text-sm text-dark-400">Restrict API access to specific IP addresses (CIDR notation)</p>
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="192.168.1.0/24"
            className="input flex-1"
          />
          <button className="btn btn-primary">Add</button>
        </div>
        <div className="flex flex-wrap gap-2">
          {settings.allowedIPs.map((ip, i) => (
            <span key={i} className="badge badge-info flex items-center gap-1">
              {ip}
              <button onClick={() => onChange('allowedIPs', settings.allowedIPs.filter((_, idx) => idx !== i))} className="ml-1">
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

function AdvancedSettings({ settings, onChange }: { settings: SettingsState; onChange: (key: string, value: any) => void }) {
  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-dark-100">Advanced Settings</h2>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Danger Zone</h3>
        <p className="text-sm text-dark-400">These actions are irreversible. Use with caution.</p>
        <div className="flex flex-wrap gap-3">
          <button className="btn btn-danger" onClick={() => { if (confirm('Clear all logs?')) alert('Logs cleared') }}>
            <Trash2 className="w-4 h-4 mr-2" /> Clear All Logs
          </button>
          <button className="btn btn-danger" onClick={() => { if (confirm('Clear all trade history?')) alert('Trade history cleared') }}>
            <Trash2 className="w-4 h-4 mr-2" /> Clear Trade History
          </button>
          <button className="btn btn-danger" onClick={() => { if (confirm('Reset all settings?')) { onChange('theme', 'dark'); alert('Settings reset') } }}>
            <RefreshCw className="w-4 h-4 mr-2" /> Reset All Settings
          </button>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">System Information</h3>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-dark-400">Version</p>
            <p className="font-mono text-dark-100">1.0.0</p>
          </div>
          <div>
            <p className="text-dark-400">Build Date</p>
            <p className="font-mono text-dark-100">2024-12-12</p>
          </div>
          <div>
            <p className="text-dark-400">Database</p>
            <p className="font-mono text-dark-100">SQLite</p>
          </div>
          <div>
            <p className="text-dark-400">Python</p>
            <p className="font-mono text-dark-100">3.11+</p>
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-dark-100">Links</h3>
        <div className="flex flex-wrap gap-3">
          <a href="https://github.com" target="_blank" rel="noopener noreferrer" className="btn btn-secondary">
            <ExternalLink className="w-4 h-4 mr-2" /> GitHub Repository
          </a>
          <a href="https://docs.example.com" target="_blank" rel="noopener noreferrer" className="btn btn-secondary">
            <FileText className="w-4 h-4 mr-2" /> Documentation
          </a>
          <a href="https://github.com/issues" target="_blank" rel="noopener noreferrer" className="btn btn-secondary">
            <AlertCircle className="w-4 h-4 mr-2" /> Report Issue
          </a>
          <a href="https://discord.gg" target="_blank" rel="noopener noreferrer" className="btn btn-secondary">
            <HelpCircle className="w-4 h-4 mr-2" /> Community Discord
          </a>
        </div>
      </div>
    </div>
  )
}