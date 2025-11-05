'use client';

import { useState, useEffect } from 'react';
import { getAccounts, type Account } from '@/lib/api';
import AccountList from '@/components/AccountList';
import AddAccountForm from '@/components/AddAccountForm';
import AddVoiceForm from '@/components/AddVoiceForm';
import VoiceList from '@/components/VoiceList';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Plus, Loader2, Mic } from 'lucide-react';
import { toast } from 'sonner';

export default function Home() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [initialLoading, setInitialLoading] = useState(true); // 初始加载状态
  const [accountsLoading, setAccountsLoading] = useState(false); // 账号列表刷新状态
  const [error, setError] = useState<string | null>(null);
  const [showAddForm, setShowAddForm] = useState(false);
  const [showAddVoiceForm, setShowAddVoiceForm] = useState(false);

  const loadAccounts = async (isInitial = false) => {
    try {
      if (isInitial) {
        setInitialLoading(true);
      } else {
        setAccountsLoading(true);
      }
      setError(null);
      const data = await getAccounts();
      setAccounts(data.accounts);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : '加载账号列表失败';
      setError(errorMessage);
      // 只在初始加载时显示错误 toast，定时刷新时静默处理
      if (isInitial) {
        toast.error(errorMessage);
      }
    } finally {
      if (isInitial) {
        setInitialLoading(false);
      } else {
        setAccountsLoading(false);
      }
    }
  };

  useEffect(() => {
    loadAccounts(true); // 初始加载
    // 每 30 秒自动刷新一次（静默刷新，不影响 UI）
    const interval = setInterval(() => loadAccounts(false), 30000);
    return () => clearInterval(interval);
  }, []);

  const handleAccountUpdated = () => {
    loadAccounts(false); // 手动刷新时使用非初始加载模式
  };

  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="mb-8">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold tracking-tight">账号管理</h1>
              <p className="mt-2 text-sm text-muted-foreground">
                管理 Minimax 账号，查看点数余量，启用和停用账号
          </p>
        </div>
            <div className="flex gap-2">
              <Button onClick={() => setShowAddVoiceForm(true)} variant="outline">
                <Mic className="mr-2 h-4 w-4" />
                添加音色
              </Button>
              <Button onClick={() => setShowAddForm(true)}>
                <Plus className="mr-2 h-4 w-4" />
                添加账号
              </Button>
            </div>
          </div>
        </div>

        <AddAccountForm
          open={showAddForm}
          onSuccess={() => {
            setShowAddForm(false);
            handleAccountUpdated();
          }}
          onCancel={() => setShowAddForm(false)}
        />

        <AddVoiceForm
          open={showAddVoiceForm}
          accounts={accounts}
          onSuccess={() => {
            setShowAddVoiceForm(false);
            toast.success('音色添加成功');
          }}
          onCancel={() => setShowAddVoiceForm(false)}
        />

        {error && (
          <Alert variant="destructive" className="mb-4">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {initialLoading ? (
          <div className="text-center py-12">
            <Loader2 className="h-8 w-8 animate-spin mx-auto text-primary" />
            <p className="mt-4 text-muted-foreground">加载中...</p>
          </div>
        ) : (
          <>
            <AccountList 
              accounts={accounts} 
              onUpdate={handleAccountUpdated}
              loading={accountsLoading}
            />
            
            {/* 音色列表 */}
            <div className="mt-12">
              <VoiceList accounts={accounts} />
            </div>
          </>
        )}
        </div>
    </div>
  );
}
