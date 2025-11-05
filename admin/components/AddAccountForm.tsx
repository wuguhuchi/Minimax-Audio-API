'use client';

import { useState } from 'react';
import { addAccount, type AddAccountRequest } from '@/lib/api';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Loader2 } from 'lucide-react';

interface AddAccountFormProps {
  open: boolean;
  onSuccess: () => void;
  onCancel: () => void;
}

export default function AddAccountForm({ open, onSuccess, onCancel }: AddAccountFormProps) {
  const [formData, setFormData] = useState<AddAccountRequest>({
    account_id: '',
    name: '',
    user_data_dir: '',
    enabled: true,
    priority: 0,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      // 如果没有填写 user_data_dir，自动生成
      if (!formData.user_data_dir) {
        formData.user_data_dir = `browser_profiles/${formData.account_id}`;
      }

      await addAccount(formData);
      // 重置表单
      setFormData({
        account_id: '',
        name: '',
        user_data_dir: '',
        enabled: true,
        priority: 0,
      });
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : '添加账号失败');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(open) => !open && onCancel()}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>添加新账号</DialogTitle>
          <DialogDescription>
            添加一个新的 Minimax 账号。首次添加后需要在浏览器窗口中手动登录。
          </DialogDescription>
        </DialogHeader>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="account_id">
              账号ID <span className="text-red-500">*</span>
            </Label>
            <Input
              id="account_id"
              required
              value={formData.account_id}
              onChange={(e) => setFormData({ ...formData, account_id: e.target.value })}
              placeholder="例如: account1"
            />
            <p className="text-xs text-muted-foreground">
              唯一标识符，只能包含字母、数字和下划线
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="name">
              账号名称 <span className="text-red-500">*</span>
            </Label>
            <Input
              id="name"
              required
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="例如: 账号1"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="user_data_dir">用户数据目录</Label>
            <Input
              id="user_data_dir"
              value={formData.user_data_dir}
              onChange={(e) => setFormData({ ...formData, user_data_dir: e.target.value })}
              placeholder="留空将自动生成: browser_profiles/{account_id}"
            />
            <p className="text-xs text-muted-foreground">
              每个账号需要独立的目录来保存登录状态
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="priority">优先级</Label>
            <Input
              id="priority"
              type="number"
              value={formData.priority}
              onChange={(e) => setFormData({ ...formData, priority: parseInt(e.target.value) || 0 })}
              placeholder="0"
            />
            <p className="text-xs text-muted-foreground">
              数字越大优先级越高，点数相同时优先使用优先级高的账号
            </p>
          </div>

          <div className="flex items-center justify-between space-x-2 rounded-md border p-4">
            <div className="space-y-0.5">
              <Label htmlFor="enabled">启用账号</Label>
              <p className="text-xs text-muted-foreground">添加后立即初始化浏览器</p>
            </div>
            <Switch
              id="enabled"
              checked={formData.enabled}
              onCheckedChange={(checked) => setFormData({ ...formData, enabled: checked })}
            />
          </div>

          <div className="flex gap-3 pt-4">
            <Button type="submit" disabled={submitting} className="flex-1">
              {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {submitting ? '添加中...' : '添加账号'}
            </Button>
            <Button type="button" variant="outline" onClick={onCancel} disabled={submitting}>
              取消
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
