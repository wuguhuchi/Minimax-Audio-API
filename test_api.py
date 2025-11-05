"""Minimax Audio API 测试脚本 - 使用 OpenAI 标准接口"""

import sys
import time
from pathlib import Path
from openai import OpenAI

# API 配置
BASE_URL = "http://127.0.0.1:8000"
API_BASE_URL = f"{BASE_URL}/v1"

# 初始化 OpenAI 客户端（兼容 Minimax API）
client = OpenAI(
    base_url=API_BASE_URL,
    api_key="VCk3JZy44Ger1_1Yje1pdyw84h84Wn2Tlnu72gkIKzE"  # Minimax API 不需要真实的 API key
)

# 测试文本列表
TEST_TEXTS = [
    "Hello, world!",
    "你好，世界！",
    "这是一个测试文本，用于验证 API 服务是否正常工作。",
    "The quick brown fox jumps over the lazy dog.",
]


def test_health():
    """测试健康检查接口"""
    print("\n" + "=" * 60)
    print("🔍 测试健康检查接口...")
    print("=" * 60)
    
    try:
        import requests
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"状态码: {response.status_code}")
        print(f"响应: {response.json()}")
        
        if response.status_code == 200:
            print("✅ 健康检查通过")
            return True
        else:
            print("❌ 健康检查失败")
            return False
    except ImportError:
        print("⚠️  需要 requests 库进行健康检查")
        return True  # 继续执行，不阻止测试
    except Exception as e:
        print(f"❌ 错误: {e}")
        return False


def test_root():
    """测试根路径"""
    print("\n" + "=" * 60)
    print("🔍 测试根路径...")
    print("=" * 60)
    
    try:
        import requests
        response = requests.get(f"{BASE_URL}/", timeout=5)
        print(f"状态码: {response.status_code}")
        print(f"响应: {response.json()}")
        return True
    except ImportError:
        print("⚠️  需要 requests 库进行根路径测试")
        return True
    except Exception as e:
        print(f"❌ 错误: {e}")
        return False


def test_speech(text: str, output_file: str = None, voice: str = "王丽冉", model: str = "speech-2.6-turbo"):
    """
    测试文本转语音接口 - 使用 OpenAI 标准接口
    
    Args:
        text: 要转换的文本
        output_file: 输出文件名（可选）
        voice: 声音类型（默认: alloy）
        model: 模型名称（默认: tts-1）
    """
    print("\n" + "=" * 60)
    print(f"🔍 测试文本转语音接口（OpenAI SDK）...")
    print("=" * 60)
    print(f"📝 输入文本: {text}")
    print(f"📏 文本长度: {len(text)} 字符")
    print(f"🎤 声音类型: {voice}")
    print(f"🤖 模型: {model}")
    
    if output_file is None:
        # 生成输出文件名
        safe_text = "".join(c for c in text[:30] if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_text = safe_text.replace(' ', '_')
        output_file = f"test_output_{safe_text}.mp3"
    
    print(f"\n📤 使用 OpenAI SDK 发送请求...")
    print(f"   Base URL: {API_BASE_URL}")
    print(f"   模型: {model}")
    print(f"   声音: {voice}")
    
    try:
        start_time = time.time()
        
        # 使用 OpenAI SDK 标准接口
        response = client.audio.speech.create(
            model=model,
            voice=voice,
            input=text,
            response_format="mp3"
        )
        
        elapsed_time = time.time() - start_time
        
        print(f"\n📥 收到响应...")
        print(f"   耗时: {elapsed_time:.2f} 秒")
        print(f"   响应类型: {type(response)}")
        
        # 保存音频文件
        output_path = Path("audio_output") / output_file
        output_path.parent.mkdir(exist_ok=True)
        
        # 使用 stream_to_file 方法保存
        response.stream_to_file(str(output_path))
        
        # 获取文件大小
        file_size = output_path.stat().st_size
        
        print(f"\n✅ 音频生成成功！")
        print(f"   📁 保存路径: {output_path}")
        print(f"   📊 文件大小: {file_size} bytes ({file_size / 1024:.2f} KB)")
        return True, output_path
            
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False, None


def test_multiple_texts():
    """测试多个文本"""
    print("\n" + "=" * 60)
    print("🔍 批量测试多个文本...")
    print("=" * 60)
    
    results = []
    for i, text in enumerate(TEST_TEXTS, 1):
        print(f"\n📝 测试 {i}/{len(TEST_TEXTS)}")
        success, path = test_speech(text, f"test_batch_{i}.mp3")
        results.append((text, success, path))
        
        if i < len(TEST_TEXTS):
            print("\n⏳ 等待 2 秒后继续下一个测试...")
            time.sleep(2)
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    success_count = sum(1 for _, success, _ in results if success)
    print(f"✅ 成功: {success_count}/{len(results)}")
    print(f"❌ 失败: {len(results) - success_count}/{len(results)}")
    
    for i, (text, success, path) in enumerate(results, 1):
        status = "✅" if success else "❌"
        print(f"{status} 测试 {i}: {text[:30]}...")
        if path:
            print(f"   文件: {path}")


def interactive_test():
    """交互式测试"""
    print("\n" + "=" * 60)
    print("🔍 交互式测试模式")
    print("=" * 60)
    
    while True:
        print("\n请输入要转换的文本（输入 'quit' 退出）:")
        text = input("> ").strip()
        
        if not text:
            continue
        
        if text.lower() in ('quit', 'exit', 'q'):
            print("👋 退出交互式测试")
            break
        
        test_speech(text)
        
        print("\n按 Enter 继续，或输入 'quit' 退出...")
        if input().lower() in ('quit', 'exit', 'q'):
            break


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 Minimax Audio API 测试脚本（使用 OpenAI SDK）")
    print("=" * 60)
    print(f"📡 API 地址: {API_BASE_URL}")
    print(f"🔗 使用 OpenAI 标准接口")
    print("=" * 60)
    
    # 检查服务是否运行
    if not test_health():
        print("\n❌ 服务未运行，请先启动 API 服务")
        print("💡 运行: uv run python api.py")
        sys.exit(1)
    
    # 测试根路径
    test_root()
    
    # 选择测试模式
    print("\n" + "=" * 60)
    print("请选择测试模式:")
    print("1. 单个文本测试（默认）")
    print("2. 批量测试")
    print("3. 交互式测试")
    print("4. 自定义文本测试")
    print("=" * 60)
    
    choice = input("\n请输入选项 (1-4，默认 1): ").strip() or "1"
    
    if choice == "1":
        # 默认测试
        test_speech("Hello, world! This is a test.")
    elif choice == "2":
        # 批量测试
        test_multiple_texts()
    elif choice == "3":
        # 交互式测试
        interactive_test()
    elif choice == "4":
        # 自定义文本
        text = input("\n请输入要转换的文本: ").strip()
        if text:
            test_speech(text)
        else:
            print("❌ 文本不能为空")
    else:
        print("❌ 无效选项")
    
    print("\n" + "=" * 60)
    print("✅ 测试完成")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 测试已取消")
        sys.exit(0)

