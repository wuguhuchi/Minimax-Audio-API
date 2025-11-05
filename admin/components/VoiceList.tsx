'use client';

import { useState, useEffect } from 'react';
import { getVoices, type Voice, type Account } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { RefreshCw, Loader2, Mic, Repeat } from 'lucide-react';
import { toast } from 'sonner';
import { syncVoice, type SyncResult } from '@/lib/api';
import { Card } from '@/components/ui/card';
import Image from 'next/image';

interface VoiceListProps {
  accounts: Account[];
}

export default function VoiceList({ accounts }: VoiceListProps) {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [syncingVoice, setSyncingVoice] = useState<string | null>(null);
  const [syncResults, setSyncResults] = useState<{ voiceName: string; results: SyncResult[] } | null>(null);

  const loadVoices = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await getVoices(); // 从配置文件读取，不需要账号ID
      setVoices(data.voices);
      toast.success(`成功加载 ${data.count} 个音色`);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : '加载音色列表失败';
      setError(errorMessage);
      toast.error(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  const handleLoadVoices = () => {
    loadVoices();
  };

  const handleSyncVoice = async (voiceName: string) => {
    try {
      setSyncingVoice(voiceName);
      setSyncResults(null);
      
      const result = await syncVoice({ voice_name: voiceName });
      
      setSyncResults({
        voiceName: result.voice_name,
        results: result.sync_results
      });
      
      const successCount = result.sync_results.filter(r => r.success).length;
      const failedCount = result.sync_results.length - successCount;
      
      if (failedCount === 0) {
        toast.success(`音色 ${voiceName} 同步成功（${successCount} 个账号）`);
      } else {
        toast.warning(`音色 ${voiceName} 同步完成：成功 ${successCount} 个，失败 ${failedCount} 个`);
      }
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : '同步音色失败';
      toast.error(errorMessage);
    } finally {
      setSyncingVoice(null);
    }
  };

  // 组件加载时自动加载音色列表
  useEffect(() => {
    loadVoices();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">音色列表</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            查看所有已配置的音色及其同步状态
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            onClick={handleLoadVoices}
            disabled={loading}
            variant="outline"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            {loading ? '加载中...' : '刷新列表'}
          </Button>
        </div>
      </div>

      {error && (
        <div className="rounded-md bg-destructive/15 p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      {syncResults && (
        <div className="rounded-md bg-card border p-4 space-y-2">
          <p className="font-semibold text-sm">音色 {syncResults.voiceName} 同步结果：</p>
          <div className="space-y-1 text-sm">
            {syncResults.results.map((result, index) => (
              <div key={index} className="flex items-center gap-2">
                {result.success ? (
                  <span className="text-green-500">✓</span>
                ) : (
                  <span className="text-red-500">✗</span>
                )}
                <span>
                  {result.account_id}: {result.success ? '成功' : `失败 - ${result.message}`}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {loading ? (
        <div className="text-center py-12">
          <Loader2 className="h-8 w-8 animate-spin mx-auto text-primary" />
          <p className="mt-4 text-muted-foreground">加载中...</p>
        </div>
      ) : voices.length === 0 ? (
        <div className="text-center py-12 bg-card rounded-lg border border-dashed">
          <Mic className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
          <p className="text-muted-foreground">暂无音色，点击右上角按钮刷新列表</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {voices.map((voice, index) => (
            <Card key={index} className="p-4 hover:shadow-md transition-shadow">
              <div className="flex items-start gap-3">
                {/* 音色图标 */}
                <div className="relative h-14 w-14 flex-shrink-0 rounded-lg overflow-hidden">
                  {voice.icon_url ? (
                    <Image
                      src={voice.icon_url}
                      alt={voice.name}
                      fill
                      className="object-cover"
                      unoptimized
                    />
                  ) : (
                    <div className="w-full h-full bg-muted flex items-center justify-center">
                      <Mic className="h-6 w-6 text-muted-foreground" />
                    </div>
                  )}
                </div>

                {/* 音色信息 */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <h4 className="text-sm font-medium truncate">{voice.name}</h4>
                      {voice.description && (
                        <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                          {voice.description}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      {voice.is_selected && (
                        <span className="text-xs bg-primary text-primary-foreground px-2 py-1 rounded">
                          已选中
                        </span>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleSyncVoice(voice.name)}
                        disabled={syncingVoice === voice.name || loading}
                        className="h-7 text-xs"
                      >
                        {syncingVoice === voice.name ? (
                          <>
                            <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                            同步中
                          </>
                        ) : (
                          <>
                            <Repeat className="h-3 w-3 mr-1" />
                            同步
                          </>
                        )}
                      </Button>
                    </div>
                  </div>

                  {/* 标签 */}
                  <div className="flex flex-wrap gap-1 mt-2">
                    {voice.tags.map((tag, tagIndex) => (
                      <span
                        key={tagIndex}
                        className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded border border-primary/20"
                      >
                        {tag}
                      </span>
                    ))}
                    {voice.extra_tags.map((tag, tagIndex) => (
                      <span
                        key={`extra-${tagIndex}`}
                        className="text-xs bg-muted text-muted-foreground px-2 py-0.5 rounded"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>

                  {/* 已同步的账号信息 */}
                  {voice.account_ids && voice.account_ids.length > 0 && (
                    <div className="mt-2 pt-2 border-t">
                      <p className="text-xs text-muted-foreground mb-1">
                        已同步到 {voice.account_ids.length} 个账号：
                      </p>
                      <div className="flex flex-wrap gap-1">
                        {voice.account_ids.map((accountId) => {
                          const account = accounts.find(acc => acc.account_id === accountId);
                          return (
                            <span
                              key={accountId}
                              className="text-xs bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 px-2 py-0.5 rounded"
                            >
                              {account ? account.name : accountId}
                            </span>
                          );
                        })}
                      </div>
                    </div>
                  )}
                  
                  {(!voice.account_ids || voice.account_ids.length === 0) && (
                    <div className="mt-2 pt-2 border-t">
                      <p className="text-xs text-muted-foreground">
                        尚未同步到任何账号
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

