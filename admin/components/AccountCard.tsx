'use client';

import { type Account } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { RefreshCw, Play, Pause, Trash2 } from 'lucide-react';

interface AccountCardProps {
  account: Account;
  onCheckCredits: () => void;
  onToggleEnabled: (enabled: boolean) => void;
  onDelete: () => void;
  checking: boolean;
}

export default function AccountCard({
  account,
  onCheckCredits,
  onToggleEnabled,
  onDelete,
  checking,
}: AccountCardProps) {
  const formatCredits = (credits: number | null) => {
    if (credits === null) return '未知';
    return credits.toLocaleString('zh-CN');
  };

  const formatDate = (dateString: string | null) => {
    if (!dateString) return '从未检查';
    const date = new Date(dateString);
    return date.toLocaleString('zh-CN');
  };

  return (
    <Card className="hover:shadow-lg transition-shadow">
      <CardHeader className="pb-3">
        <div className="flex justify-between items-start">
          <div>
            <CardTitle className="text-lg">{account.name}</CardTitle>
            <p className="text-sm text-muted-foreground mt-1">ID: {account.account_id}</p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={account.enabled ? 'default' : 'secondary'}>
              {account.enabled ? '已启用' : '已停用'}
            </Badge>
            <Badge variant={account.is_available ? 'default' : 'destructive'}>
              {account.is_available ? '已登录' : '未登录'}
            </Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <div className="flex justify-between items-center">
            <span className="text-sm text-muted-foreground">剩余点数</span>
            <span className="text-2xl font-bold text-primary">{formatCredits(account.credits)}</span>
          </div>
          <div>
            <span className="text-sm text-muted-foreground">最后检查</span>
            <p className="text-xs text-muted-foreground mt-1">{formatDate(account.last_checked)}</p>
          </div>
        </div>

        {account.error_message && (
          <Alert variant="destructive">
            <AlertDescription className="text-xs">{account.error_message}</AlertDescription>
          </Alert>
        )}

        <div className="flex gap-2 pt-2">
          <Button
            onClick={onCheckCredits}
            disabled={checking}
            variant="outline"
            size="sm"
            className="flex-1"
          >
            <RefreshCw className={`h-4 w-4 mr-1 ${checking ? 'animate-spin' : ''}`} />
            {checking ? '检查中...' : '刷新'}
          </Button>

          <Button
            onClick={() => onToggleEnabled(!account.enabled)}
            variant={account.enabled ? 'secondary' : 'default'}
            size="sm"
            className="flex-1"
          >
            {account.enabled ? (
              <>
                <Pause className="h-4 w-4 mr-1" />
                停用
              </>
            ) : (
              <>
                <Play className="h-4 w-4 mr-1" />
                启用
              </>
            )}
          </Button>

          <Button
            onClick={onDelete}
            variant="destructive"
            size="sm"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
