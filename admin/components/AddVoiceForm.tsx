'use client';

import { useState } from 'react';
import { type Account, type AddVoiceRequest } from '@/lib/api';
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
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Loader2, Upload, CheckCircle2, XCircle } from 'lucide-react';
import { type SyncResult } from '@/lib/api';

interface AddVoiceFormProps {
  open: boolean;
  accounts: Account[];
  onSuccess: () => void;
  onCancel: () => void;
}

export default function AddVoiceForm({ open, accounts, onSuccess, onCancel }: AddVoiceFormProps) {
  const [formData, setFormData] = useState<Omit<AddVoiceRequest, 'audio_file_path'>>({
    language: 'Chinese (Mandarin)',
    voice_name: '',
    gender: 'Female',
    test_text: '您好,很高兴能为您提供配音服务。选择您感兴趣的音色,让我们一起开启声音创作的奇幻之旅吧。',
    description: '',
    account_id: '',
  });
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [syncResults, setSyncResults] = useState<SyncResult[] | null>(null);

  // 可用的语言选项
  const languages = [
    'Chinese (Mandarin)',
    'English',
    'Japanese',
    'Korean',
    'Spanish',
    'French',
    'German',
    'Italian',
    'Portuguese',
    'Russian',
  ];

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      // 验证文件大小（最大 20MB）
      const maxSize = 20 * 1024 * 1024; // 20MB
      if (file.size > maxSize) {
        setError(`文件大小超过限制（最大 20MB）: ${(file.size / 1024 / 1024).toFixed(2)}MB`);
        return;
      }

      // 验证文件格式
      const validExtensions = ['.wav', '.mp3', '.mpeg', '.mp4', '.m4a', '.avi', '.mov', '.wmv', '.flv', '.mkv', '.webm'];
      const fileExtension = '.' + file.name.split('.').pop()?.toLowerCase();
      if (!validExtensions.includes(fileExtension)) {
        setError(`不支持的音频文件格式: ${fileExtension}，支持的格式: ${validExtensions.join(', ')}`);
        return;
      }

      setAudioFile(file);
      setError(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!audioFile) {
      setError('请选择音频文件');
      return;
    }

    if (!formData.voice_name.trim()) {
      setError('请输入音色名称');
      return;
    }

    if (!formData.test_text || !formData.test_text.trim()) {
      setError('请输入测试文本');
      return;
    }

    setSubmitting(true);

    try {
      // 创建 FormData 来上传文件
      const formDataToSend = new FormData();
      formDataToSend.append('audio_file', audioFile);
      formDataToSend.append('language', formData.language);
      formDataToSend.append('voice_name', formData.voice_name);
      formDataToSend.append('gender', formData.gender);
      if (formData.test_text) {
        formDataToSend.append('test_text', formData.test_text);
      }
      if (formData.description) {
        formDataToSend.append('description', formData.description);
      }
      if (formData.account_id) {
        formDataToSend.append('account_id', formData.account_id);
      }

      // 使用 API 代理路径，避免跨域问题
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '/api';
      const response = await fetch(`${API_BASE_URL}/voices/add`, {
        method: 'POST',
        body: formDataToSend,
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || '添加音色失败');
      }

      const result = await response.json();
      
      // 显示同步结果
      if (result.sync_results && result.sync_results.length > 0) {
        setSyncResults(result.sync_results);
      } else {
        setSyncResults(null);
      }
      
      // 重置表单
      setFormData({
        language: 'Chinese (Mandarin)',
        voice_name: '',
        gender: 'Female',
        test_text: '',
        description: '',
        account_id: '',
      });
      setAudioFile(null);
      
      // 延迟关闭，让用户看到同步结果
      if (result.sync_results && result.sync_results.length > 0) {
        setTimeout(() => {
          onSuccess();
        }, 3000);
      } else {
        onSuccess();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '添加音色失败');
    } finally {
      setSubmitting(false);
    }
  };

  // 重置表单
  const handleCancel = () => {
    setFormData({
      language: 'Chinese (Mandarin)',
      voice_name: '',
      gender: 'Female',
      test_text: '',
      description: '',
      account_id: '',
    });
    setAudioFile(null);
    setError(null);
    setSyncResults(null);
    onCancel();
  };

  return (
    <Dialog open={open} onOpenChange={(open) => !open && handleCancel()}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>添加新音色</DialogTitle>
          <DialogDescription>
            上传音频文件并配置音色信息。支持的音频格式：WAV, MP3, MPEG, MP4, M4A, AVI, MOV, WMV, FLV, MKV, WEBM（最大 20MB）
          </DialogDescription>
        </DialogHeader>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {syncResults && syncResults.length > 0 && (
          <Alert>
            <AlertDescription>
              <div className="space-y-2">
                <p className="font-semibold">音色同步结果：</p>
                <div className="space-y-1 text-sm">
                  {syncResults.map((result, index) => (
                    <div key={index} className="flex items-center gap-2">
                      {result.success ? (
                        <CheckCircle2 className="h-4 w-4 text-green-500" />
                      ) : (
                        <XCircle className="h-4 w-4 text-red-500" />
                      )}
                      <span>
                        {result.account_id}: {result.success ? '成功' : `失败 - ${result.message}`}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </AlertDescription>
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* 音频文件上传 */}
          <div className="space-y-2">
            <Label htmlFor="audio_file">
              音频文件 <span className="text-red-500">*</span>
            </Label>
            <div className="flex items-center gap-2">
              <Input
                id="audio_file"
                type="file"
                accept=".wav,.mp3,.mpeg,.mp4,.m4a,.avi,.mov,.wmv,.flv,.mkv,.webm,audio/*"
                onChange={handleFileChange}
                disabled={submitting}
                className="flex-1"
              />
            </div>
            {audioFile && (
              <p className="text-xs text-muted-foreground">
                已选择: {audioFile.name} ({(audioFile.size / 1024 / 1024).toFixed(2)} MB)
              </p>
            )}
            <p className="text-xs text-muted-foreground">
              支持 10-60 秒的清晰语音片段，用于克隆音色
            </p>
          </div>

          {/* 语言选择 */}
          <div className="space-y-2">
            <Label htmlFor="language">
              语言 <span className="text-red-500">*</span>
            </Label>
            <Select
              value={formData.language}
              onValueChange={(value) => setFormData({ ...formData, language: value })}
              disabled={submitting}
            >
              <SelectTrigger id="language">
                <SelectValue placeholder="选择语言" />
              </SelectTrigger>
              <SelectContent>
                {languages.map((lang) => (
                  <SelectItem key={lang} value={lang}>
                    {lang}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* 音色名称 */}
          <div className="space-y-2">
            <Label htmlFor="voice_name">
              音色名称 <span className="text-red-500">*</span>
            </Label>
            <Input
              id="voice_name"
              required
              value={formData.voice_name}
              onChange={(e) => setFormData({ ...formData, voice_name: e.target.value })}
              placeholder="例如: 温柔女声"
              disabled={submitting}
            />
          </div>

          {/* 性别选择 */}
          <div className="space-y-2">
            <Label htmlFor="gender">
              性别 <span className="text-red-500">*</span>
            </Label>
            <Select
              value={formData.gender}
              onValueChange={(value) => setFormData({ ...formData, gender: value })}
              disabled={submitting}
            >
              <SelectTrigger id="gender">
                <SelectValue placeholder="选择性别" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="Male">Male（男声）</SelectItem>
                <SelectItem value="Female">Female（女声）</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* 测试文本（必填） */}
          <div className="space-y-2">
            <Label htmlFor="test_text">
              测试文本 <span className="text-red-500">*</span>
            </Label>
            <Textarea
              id="test_text"
              required
              value={formData.test_text}
              onChange={(e) => setFormData({ ...formData, test_text: e.target.value })}
              placeholder="用于生成预览的文本，例如: 您好,很高兴能为您提供配音服务。"
              rows={3}
              disabled={submitting}
            />
            <p className="text-xs text-muted-foreground">
              系统会使用此文本生成预览音频供您确认音色效果
            </p>
          </div>

          {/* 描述（可选） */}
          <div className="space-y-2">
            <Label htmlFor="description">描述（可选）</Label>
            <Textarea
              id="description"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="音色的描述信息"
              rows={3}
              disabled={submitting}
            />
          </div>

          {/* 账号选择（可选） */}
          {accounts.length > 0 && (
            <div className="space-y-2">
              <Label htmlFor="account_id">使用账号（可选）</Label>
              <Select
                value={formData.account_id || 'auto'}
                onValueChange={(value) => setFormData({ ...formData, account_id: value === 'auto' ? '' : value })}
                disabled={submitting}
              >
                <SelectTrigger id="account_id">
                  <SelectValue placeholder="自动选择最佳账号" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">自动选择最佳账号</SelectItem>
                  {accounts
                    .filter((acc) => acc.enabled && acc.is_available)
                    .map((acc) => (
                      <SelectItem key={acc.account_id} value={acc.account_id}>
                        {acc.name} ({acc.account_id}) - {acc.credits ?? '未知'} 点数
                      </SelectItem>
                    ))}
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">
                不指定则自动选择点数最多的可用账号
              </p>
            </div>
          )}

          <div className="flex gap-3 pt-4">
            <Button type="submit" disabled={submitting || !audioFile} className="flex-1">
              {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {submitting ? '上传中...' : '添加音色'}
            </Button>
            <Button type="button" variant="outline" onClick={handleCancel} disabled={submitting}>
              取消
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

