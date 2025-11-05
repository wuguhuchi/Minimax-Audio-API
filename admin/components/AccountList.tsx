'use client';

import { useState } from 'react';
import { type Account, checkAccountCredits, checkAllCredits, updateAccount, deleteAccount } from '@/lib/api';
import AccountCard from './AccountCard';
import { Button } from '@/components/ui/button';
import { RefreshCw, Loader2 } from 'lucide-react';
import { toast } from 'sonner';

interface AccountListProps {
  accounts: Account[];
  onUpdate: () => void;
  loading?: boolean; // 可选的加载状态
}

export default function AccountList({ accounts, onUpdate, loading = false }: AccountListProps) {
  const [checking, setChecking] = useState<string | null>(null);
  const [checkingAll, setCheckingAll] = useState(false);

  const handleCheckCredits = async (accountId: string) => {
    try {
      setChecking(accountId);
      await checkAccountCredits(accountId);
      onUpdate();
      toast.success('点数已刷新');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '检查点数失败');
    } finally {
      setChecking(null);
    }
  };

  const handleCheckAll = async () => {
    try {
      setCheckingAll(true);
      await checkAllCredits();
      onUpdate();
      toast.success('所有账号点数已刷新');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '检查所有账号点数失败');
    } finally {
      setCheckingAll(false);
    }
  };

  const handleToggleEnabled = async (accountId: string, enabled: boolean) => {
    try {
      await updateAccount(accountId, { enabled });
      onUpdate();
      toast.success(enabled ? '账号已启用' : '账号已停用');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '更新账号状态失败');
    }
  };

  const handleDelete = async (accountId: string) => {
    if (!confirm(`确定要删除账号 "${accountId}" 吗？此操作不可恢复。`)) {
      return;
    }
    try {
      await deleteAccount(accountId);
      onUpdate();
      toast.success('账号已删除');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '删除账号失败');
    }
  };

  if (accounts.length === 0) {
    return (
      <div className="text-center py-12 bg-card rounded-lg border border-dashed">
        <p className="text-muted-foreground">暂无账号，点击右上角按钮添加账号</p>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-4 flex justify-end items-center gap-2">
        {loading && (
          <span className="text-sm text-muted-foreground flex items-center gap-1">
            <Loader2 className="h-3 w-3 animate-spin" />
            正在刷新账号列表...
          </span>
        )}
        <Button
          onClick={handleCheckAll}
          disabled={checkingAll || loading}
          variant="outline"
        >
          <RefreshCw className={`h-4 w-4 mr-2 ${checkingAll ? 'animate-spin' : ''}`} />
          {checkingAll ? '检查中...' : '刷新所有点数'}
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {accounts.map((account) => (
          <AccountCard
            key={account.account_id}
            account={account}
            onCheckCredits={() => handleCheckCredits(account.account_id)}
            onToggleEnabled={(enabled) => handleToggleEnabled(account.account_id, enabled)}
            onDelete={() => handleDelete(account.account_id)}
            checking={checking === account.account_id}
          />
        ))}
      </div>
    </div>
  );
}
