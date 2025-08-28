import asyncio
import os
import sys
import argparse
from claude_code_sdk import ClaudeSDKClient, ClaudeCodeOptions
from dotenv import load_dotenv
from typing import Optional

# Load environment variables
load_dotenv()
class VerifyReferenceAgent:
    """Reference Check"""
    
    def __init__(self):
        # Configure MCP servers using uv to run Python scripts
        self.mcp_servers = {
            "searching": {
                "command": "uv",
                "args": ["run", "python", "run_searching_server.py"],
                "env": {
                    "SERPER_API_KEY": os.environ.get("SERPER_API_KEY", ""),
                    "JINA_API_KEY": os.environ.get("JINA_API_KEY", ""),
                    "PERPLEXITY_API_KEY": os.environ.get("PERPLEXITY_API_KEY", ""),
                    "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
                    "OPENROUTER_API_KEY": os.environ.get("OPENROUTER_API_KEY", ""),
                    "OPENROUTER_BASE_URL": os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                    "FIRECRAWL_API_KEY": os.environ.get("FIRECRAWL_API_KEY", "")
                }
            },
            "reading": {
                "command": "uv",
                "args": ["run", "python", "run_reading_server.py"],
                "env": {
                    "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", ""),
                    "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")
                }
            },
            "reasoning": {
                "command": "uv",
                "args": ["run", "python", "run_reasoning_server.py"],
                "env": {
                    "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", ""),
                    "OPENROUTER_API_KEY": os.environ.get("OPENROUTER_API_KEY", ""),
                    "OPENROUTER_BASE_URL": os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
                }
            },
        }
        
        # Configure allowed tools from all MCP servers
        self.allowed_tools = [
            # Vision MCP server tools
            
            "mcp__searching__scrape_website",
            "mcp__searching__perplexity_search",
            
            # Reading MCP server tools
            "mcp__reading__pdf_question_answer",
            "mcp__reading__read_file",
            "mcp__reading__text_question_answer",
            
            # Reasoning MCP server tools
            "mcp__reasoning__reasoning",
            
            # Python MCP server tools (E2B sandbox)
            
            # Standard Claude Code tools
            "Read",
            "Write",
            #"Edit",
            "Bash",
            "TodoWrite",
            "Glob",
            "Grep",
            "Task",
            "LS"
            #"WebSearch",
            #"WebFetch"
        ]
        
        self.system_prompt = """
You are a reference check agent. you task is to read a a bunch of documents and verify some key fact in the documents
"""

    async def query(self, prompt: str, max_turns: int = 100, stream: bool = True):
        """
        Execute a query with the GAIA agent.
        
        Args:
            prompt: The user's query or task
            max_turns: Maximum conversation turns (default: 10)
            stream: Whether to stream responses (default: True)
        """
        async with ClaudeSDKClient(
            options=ClaudeCodeOptions(
                mcp_servers=self.mcp_servers,
                allowed_tools=self.allowed_tools,
                system_prompt=self.system_prompt,
                max_turns=max_turns,
                model="claude-3-7-sonnet-20250219"
            )
        ) as client:
            # Send the query
            await client.query(prompt)
            
            # Process and display responses
            if stream:
                async for message in client.receive_response():
                    await self._handle_message(message)
            else:
                # Collect all responses without streaming
                responses = []
                async for message in client.receive_response():
                    responses.append(message)
                return responses
    
    async def _handle_message(self, message):
        """Handle and display messages from the Claude SDK."""
        if hasattr(message, 'content'):
            for block in message.content:
                if hasattr(block, 'type'):
                    if block.type == 'tool_use':
                        # Display tool usage
                        #tool_name = block.name.replace('mcp__vision__', '').replace('mcp__searching__', '')
                        print(f"\n🔧 [Using tool: {block.name}]", flush=True)
                        if hasattr(block, 'input') and block.input:
                            # Show key parameters for context
                            if isinstance(block.input, dict):
                                params = ', '.join([f"{k}={str(v)[:50]}..." if len(str(v)) > 50 else f"{k}={v}" 
                                                  for k, v in list(block.input.items())[:3]])
                                print(f"   Parameters: {params}\n", flush=True)
                    elif hasattr(block, 'text'):
                        print(block.text + "\n", end='', flush=True)
                elif hasattr(block, 'text'):
                    print(block.text + "\n", end='', flush=True)
        
        # Handle result messages
        if type(message).__name__ == "ResultMessage":
            if hasattr(message, 'total_cost_usd'):
                print(f"\n\n💰 Total cost: ${message.total_cost_usd:.4f}")
            print("\n✅ Task complete!\n")

async def main():
    """Main entry point with command-line argument support."""
    # Set up argument parser
    parser = argparse.ArgumentParser(
        description="GAIA Agent - Multimodal AI Assistant with vision and search capabilities",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "question",
        nargs="?",
        help="Question to ask GAIA (if not provided, runs in interactive mode)"
    )
    
    parser.add_argument(
        "--max-turns",
        "-t",
        type=int,
        default=50,
        help="Maximum conversation turns (default: 10)"
    )
    
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Disable streaming output (wait for complete response)"
    )
    
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Minimal output (no banner or decorations)"
    )
    
    args = parser.parse_args()
    
    # Create agent instance
    agent = VerifyReferenceAgent()
    question = """
    任务目标
    系统性阅读 ./knowledge_base 的所有调研报告，提取并整理关键数据和重要事实信息，输出结构化的数据总结，以便在数据展示系统中使用。
    具体要求
    1. 数据采集标准
    请按以下类别提取信息：

    市场规模数据：包括总市场规模、细分市场规模、区域市场规模
    增长率数据：年增长率、复合年增长率(CAGR)、预测增长率
    市场份额：主要企业市场份额、产品类别占比、地区分布
    用户/消费者数据：用户规模、渗透率、偏好比例、满意度评分
    关键时间节点：数据年份、预测期间、重要里程碑

    2. 信息提取格式
    每条关键信息请包含：
    {
    "指标名称": "具体指标描述",
    "数值": "具体数值（保留原始单位）",
    "时间范围": "YYYY年 或 YYYY-YYYY年",
    "数据来源": "报告名称/机构",
    "置信度": "高/中/低",
    "补充说明": "重要背景或限定条件"
    }
    3. 重点关注领域

    核心数值指标：提取所有带有具体数字的关键指标（金额、百分比、数量等）
    趋势判断：识别上升/下降/稳定等趋势描述
    对比数据：不同时期、不同地区、不同产品的对比数据
    预测数据：未来预测值及其依据

    4. 输出要求

    分类汇总：将相似指标归类（如所有市场规模数据归为一类）
    去重处理：相同指标出现多次时，标注所有来源并说明差异
    数据验证：标注数据之间的一致性或矛盾之处
    重要性标记：用⭐标记最关键的TOP 10数据点

    5. 最终输出格式
    ## 核心数据总结

    ### 1. 市场规模类
    - [指标1]：数值 | 时间范围 | 来源
    - [指标2]：数值 | 时间范围 | 来源

    ### 2. 增长率类
    - [指标1]：数值 | 时间范围 | 来源
    - [指标2]：数值 | 时间范围 | 来源

    ### 3. 用户/消费者类
    - [指标1]：数值 | 时间范围 | 来源
    - [指标2]：数值 | 时间范围 | 来源

    ### 4. 关键发现
    - 最重要的3-5个数据洞察
    - 数据之间的关联性分析
    - 需要特别注意的异常或矛盾

    ### 5. 数据完整性评估
    - 数据覆盖度：[完整/部分/缺失]
    - 数据时效性：[最新数据年份]
    - 数据可靠性：[高/中/低]
    6. 处理流程

    首先快速浏览所有报告，了解整体内容范围
    逐份深度阅读，提取关键数据点
    交叉验证不同报告中的相同指标
    整理归类，生成结构化输出
    标注数据质量和可信度

    特别注意

    保持数据的原始精确性，不要四舍五入
    明确标注数据的计量单位（亿元、万人、%等）
    如有图表数据，也请提取关键数值
    注意识别预测数据vs历史数据的区别

    请开始处理文件夹中的所有调研报告，并按上述格式输出总结。

    """
    # If a question is provided, run it and exit
    if question:
        
        try:
            await agent.query(
                prompt=question, 
                max_turns=args.max_turns,
                stream=not args.no_stream
            )
            
            if not args.quiet:
                print("\n" + "=" * 50)
                print("✅ Request completed successfully!")
        except Exception as e:
            print(f"\n❌ Error: {e}", file=sys.stderr)
            sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Fatal error: {e}", file=sys.stderr)
        sys.exit(1)