import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatNumber(num: number, decimals: number = 2): string {
  if (num >= 1e9) return (num / 1e9).toFixed(decimals) + 'B'
  if (num >= 1e6) return (num / 1e6).toFixed(decimals) + 'M'
  if (num >= 1e3) return (num / 1e3).toFixed(decimals) + 'K'
  return num.toFixed(decimals)
}

export function formatCurrency(num: number, currency: string = 'USD', decimals: number = 2): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num)
}

export function formatPercent(num: number, decimals: number = 2): string {
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(decimals)}%`
}

export function formatPnl(pnl: number): string {
  const sign = pnl > 0 ? '+' : ''
  return `${sign}${formatCurrency(Math.abs(pnl))}`
}

export function formatPrice(price: number, precision: number = 5): string {
  return price.toFixed(precision)
}

export function formatVolume(volume: number): string {
  if (volume >= 1e9) return (volume / 1e9).toFixed(2) + 'B'
  if (volume >= 1e6) return (volume / 1e6).toFixed(2) + 'M'
  if (volume >= 1e3) return (volume / 1e3).toFixed(2) + 'K'
  return volume.toFixed(2)
}

export function getPnlColor(pnl: number): string {
  if (pnl > 0) return 'text-accent-green'
  if (pnl < 0) return 'text-accent-red'
  return 'text-dark-400'
}

export function getPnlBgColor(pnl: number): string {
  if (pnl > 0) return 'bg-accent-green/10'
  if (pnl < 0) return 'bg-accent-red/10'
  return 'bg-dark-400/10'
}

export function getSideColor(side: string): string {
  if (side.toLowerCase() === 'buy' || side.toLowerCase() === 'long') return 'text-accent-green'
  if (side.toLowerCase() === 'sell' || side.toLowerCase() === 'short') return 'text-accent-red'
  return 'text-dark-400'
}

export function getStatusColor(status: string): string {
  switch (status.toLowerCase()) {
    case 'running':
    case 'active':
    case 'filled':
    case 'completed':
      return 'text-accent-green'
    case 'stopped':
    case 'inactive':
    case 'cancelled':
      return 'text-dark-400'
    case 'paused':
    case 'pending':
      return 'text-accent-yellow'
    case 'error':
    case 'failed':
    case 'rejected':
      return 'text-accent-red'
    default:
      return 'text-dark-400'
  }
}

export function getStatusBgColor(status: string): string {
  switch (status.toLowerCase()) {
    case 'running':
    case 'active':
    case 'filled':
    case 'completed':
      return 'bg-accent-green/10'
    case 'stopped':
    case 'inactive':
    case 'cancelled':
      return 'bg-dark-400/10'
    case 'paused':
    case 'pending':
      return 'bg-accent-yellow/10'
    case 'error':
    case 'failed':
    case 'rejected':
      return 'bg-accent-red/10'
    default:
      return 'bg-dark-400/10'
  }
}

export function timeAgo(date: string | Date): string {
  const now = new Date()
  const then = new Date(date)
  const diffMs = now.getTime() - then.getTime()
  const diffSecs = Math.floor(diffMs / 1000)
  const diffMins = Math.floor(diffSecs / 60)
  const diffHours = Math.floor(diffMins / 60)
  const diffDays = Math.floor(diffHours / 24)

  if (diffSecs < 60) return 'just now'
  if (diffMins < 60) return `${diffMins}m ago`
  if (diffHours < 24) return `${diffHours}h ago`
  if (diffDays < 7) return `${diffDays}d ago`
  return then.toLocaleDateString()
}

export function generateId(): string {
  return crypto.randomUUID()
}

export function debounce<T extends (...args: any[]) => any>(
  func: T,
  wait: number
): (...args: Parameters<T>) => void {
  let timeout: NodeJS.Timeout | null = null
  return (...args: Parameters<T>) => {
    if (timeout) clearTimeout(timeout)
    timeout = setTimeout(() => func(...args), wait)
  }
}

export function throttle<T extends (...args: any[]) => any>(
  func: T,
  limit: number
): (...args: Parameters<T>) => void {
  let inThrottle = false
  return (...args: Parameters<T>) => {
    if (!inThrottle) {
      func(...args)
      inThrottle = true
      setTimeout(() => (inThrottle = false), limit)
    }
  }
}

export function deepClone<T>(obj: T): T {
  return JSON.parse(JSON.stringify(obj))
}

export function isEqual(a: any, b: any): boolean {
  return JSON.stringify(a) === JSON.stringify(b)
}

export function sleep(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms))
}

export function retry<T>(
  fn: () => Promise<T>,
  retries: number = 3,
  delay: number = 1000
): Promise<T> {
  return fn().catch(err => {
    if (retries <= 0) throw err
    return sleep(delay).then(() => retry(fn, retries - 1, delay * 2))
  })
}