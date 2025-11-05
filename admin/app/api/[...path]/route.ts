// Next.js API Route - 作为后端 API 的代理
// 解决跨域问题并传递认证信息

import { NextRequest, NextResponse } from 'next/server';

// 在 Docker 环境中，后端 API 通过服务名访问
// 在开发环境中，使用 NEXT_PUBLIC_API_URL
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// API Key 从环境变量读取（服务端变量，不会暴露给客户端）
// 在 Docker 中通过 docker-compose.yml 传递
const API_KEY = process.env.API_KEY || '';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const resolvedParams = await params;
  return handleRequest(request, resolvedParams, 'GET');
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const resolvedParams = await params;
  return handleRequest(request, resolvedParams, 'POST');
}

export async function PUT(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const resolvedParams = await params;
  return handleRequest(request, resolvedParams, 'PUT');
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const resolvedParams = await params;
  return handleRequest(request, resolvedParams, 'DELETE');
}

async function handleRequest(
  request: NextRequest,
  params: { path: string[] },
  method: string
) {
  try {
    // 构建目标 URL
    const path = params.path.join('/');
    
    // 确保 API_BASE_URL 不以 / 结尾，path 不以 / 开头
    const baseUrl = API_BASE_URL.endsWith('/') ? API_BASE_URL.slice(0, -1) : API_BASE_URL;
    const cleanPath = path.startsWith('/') ? path.slice(1) : path;
    const fullPath = cleanPath ? `${baseUrl}/${cleanPath}` : baseUrl;
    
    const url = new URL(fullPath);
    
    // 复制查询参数
    request.nextUrl.searchParams.forEach((value: string, key: string) => {
      url.searchParams.append(key, value);
    });

    console.log(`[API Proxy] ${method} ${url.toString()}`);

    // 准备请求头
    const headers: HeadersInit = {};

    // 添加 API Key 认证（如果配置了）
    if (API_KEY) {
      headers['Authorization'] = `Bearer ${API_KEY}`;
      headers['X-API-Key'] = API_KEY;
      console.log('[API Proxy] API Key configured');
    } else {
      console.warn('[API Proxy] API Key not configured');
    }

    // 准备请求选项
    const options: RequestInit = {
      method,
      headers,
    };

    // 对于 POST/PUT 请求，转发请求体
    if (method === 'POST' || method === 'PUT' || method === 'PATCH') {
      const contentType = request.headers.get('content-type');
      
      if (contentType?.includes('multipart/form-data')) {
        // 处理文件上传（multipart/form-data）
        const formData = await request.formData();
        // 不设置 Content-Type，让 fetch 自动设置（包含 boundary）
        options.body = formData;
      } else {
        // 处理 JSON 或其他内容类型
        if (contentType) {
          headers['Content-Type'] = contentType;
        } else {
          headers['Content-Type'] = 'application/json';
        }
        const body = await request.text();
        if (body) {
          options.body = body;
        }
      }
    }

    // 转发请求到后端 API
    const response = await fetch(url.toString(), options);

    // 如果响应失败，先尝试获取错误信息
    if (!response.ok) {
      const contentType = response.headers.get('content-type');
      let errorDetail = `HTTP ${response.status}: ${response.statusText}`;
      
      try {
        if (contentType?.includes('application/json')) {
          const errorData = await response.json();
          errorDetail = errorData.detail || errorData.message || JSON.stringify(errorData);
        } else {
          const errorText = await response.text();
          errorDetail = errorText || errorDetail;
        }
      } catch (e) {
        // 如果无法解析错误响应，使用默认错误信息
      }
      
      console.error(`[API Proxy] Error ${response.status}:`, errorDetail);
      return NextResponse.json(
        { detail: errorDetail },
        { status: response.status }
      );
    }

    // 获取响应数据
    const contentType = response.headers.get('content-type');
    
    if (contentType?.includes('application/json')) {
      const data = await response.json();
      return NextResponse.json(data, { status: response.status });
    } else if (contentType?.includes('audio/')) {
      // 音频文件流
      const blob = await response.blob();
      return new NextResponse(blob, {
        status: response.status,
        headers: {
          'Content-Type': contentType,
          'Content-Disposition': response.headers.get('content-disposition') || '',
        },
      });
    } else {
      // 其他类型
      const text = await response.text();
      return new NextResponse(text, {
        status: response.status,
        headers: {
          'Content-Type': contentType || 'text/plain',
        },
      });
    }
  } catch (error) {
    console.error('[API Proxy] Exception:', error);
    const errorMessage = error instanceof Error ? error.message : '未知错误';
    const errorStack = error instanceof Error ? error.stack : undefined;
    
    return NextResponse.json(
      { 
        detail: `代理请求失败: ${errorMessage}`,
        error: process.env.NODE_ENV === 'development' ? errorStack : undefined,
        api_base_url: API_BASE_URL,
        has_api_key: !!API_KEY,
      },
      { status: 500 }
    );
  }
}

