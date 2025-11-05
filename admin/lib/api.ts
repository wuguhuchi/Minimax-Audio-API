// API 客户端

// 使用 Next.js API Route 代理，避免跨域问题
// 在客户端始终使用相对路径 /api，Next.js API Route 会自动代理到后端并添加认证
// 注意：不要使用 NEXT_PUBLIC_API_URL 直接访问后端，因为会有跨域和认证问题
const API_BASE_URL = '/api';

export interface Account {
  account_id: string;
  name: string;
  credits: number | null;
  is_available: boolean;
  enabled: boolean;
  priority: number;
  last_checked: string | null;
  error_message: string | null;
}

export interface AccountsResponse {
  accounts: Account[];
}

export interface AddAccountRequest {
  account_id: string;
  name: string;
  user_data_dir: string;
  enabled: boolean;
  priority: number;
}

export interface UpdateAccountRequest {
  enabled?: boolean;
  priority?: number;
}

// 获取所有账号
export async function getAccounts(): Promise<AccountsResponse> {
  const response = await fetch(`${API_BASE_URL}/accounts`);
  if (!response.ok) {
    throw new Error('获取账号列表失败');
  }
  return response.json();
}

// 添加账号
export async function addAccount(data: AddAccountRequest): Promise<{ message: string; account_id: string }> {
  const response = await fetch(`${API_BASE_URL}/accounts/add`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '添加账号失败');
  }
  return response.json();
}

// 更新账号
export async function updateAccount(
  accountId: string,
  data: UpdateAccountRequest
): Promise<{ message: string; account_id: string }> {
  const response = await fetch(`${API_BASE_URL}/accounts/${accountId}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '更新账号失败');
  }
  return response.json();
}

// 删除账号
export async function deleteAccount(accountId: string): Promise<{ message: string; account_id: string }> {
  const response = await fetch(`${API_BASE_URL}/accounts/${accountId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '删除账号失败');
  }
  return response.json();
}

// 检查账号点数
export async function checkAccountCredits(accountId: string): Promise<{
  account_id: string;
  credits: number | null;
  is_available: boolean;
  error_message: string | null;
}> {
  const response = await fetch(`${API_BASE_URL}/accounts/${accountId}/check-credits`, {
    method: 'POST',
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '检查点数失败');
  }
  return response.json();
}

// 检查所有账号点数
export async function checkAllCredits(): Promise<AccountsResponse> {
  const response = await fetch(`${API_BASE_URL}/accounts/check-all-credits`, {
    method: 'POST',
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '检查所有账号点数失败');
  }
  return response.json();
}

// ==================== 音色管理 API ====================

export interface AddVoiceRequest {
  audio_file_path: string;
  language: string;
  test_text?: string;
  voice_name: string;
  gender: string;
  description?: string;
  account_id?: string;
}

export interface SyncResult {
  account_id: string;
  success: boolean;
  message: string;
}

export interface AddVoiceResponse {
  message: string;
  voice: {
    voice_name: string;
    language: string;
    gender: string;
    description?: string;
    status: string;
    message: string;
  };
  account_id: string;
  sync_results?: SyncResult[];
}

// 添加音色
export async function addVoice(data: AddVoiceRequest): Promise<AddVoiceResponse> {
  const response = await fetch(`${API_BASE_URL}/voices/add`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '添加音色失败');
  }
  return response.json();
}

// 获取音色列表
export interface Voice {
  name: string;
  icon_url: string;
  tags: string[];
  extra_tags: string[];
  description: string;
  is_selected: boolean;
  account_ids?: string[]; // 已同步到的账号ID列表
  language?: string;
  gender?: string;
}

export interface VoicesResponse {
  message: string;
  voices: Voice[];
  account_id: string;
  count: number;
}

export async function getVoices(accountId?: string): Promise<VoicesResponse> {
  const url = accountId 
    ? `${API_BASE_URL}/voices?account_id=${encodeURIComponent(accountId)}`
    : `${API_BASE_URL}/voices`;
  const response = await fetch(url);
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '获取音色列表失败');
  }
  return response.json();
}

// 同步音色到其他账号
export interface SyncVoiceRequest {
  voice_name: string;
  account_id?: string; // 可选：指定同步到的账号，如果不指定则同步到所有启用的账号
}

export interface SyncVoiceResponse {
  message: string;
  voice_name: string;
  sync_results: SyncResult[];
}

export async function syncVoice(data: SyncVoiceRequest): Promise<SyncVoiceResponse> {
  const response = await fetch(`${API_BASE_URL}/voices/sync`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '同步音色失败');
  }
  return response.json();
}

