#!/bin/bash

# SSH免密登录设置脚本
# 使用方法: ./add_ssh_key.sh "你的公钥内容"

if [ $# -eq 0 ]; then
    echo "使用方法: $0 '你的SSH公钥'"
    echo "例如: $0 'ssh-rsa AAAAB3NzaC1... user@email.com'"
    exit 1
fi

PUBLIC_KEY="$1"

# 创建.ssh目录（如果不存在）
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# 备份现有的authorized_keys
if [ -f ~/.ssh/authorized_keys ]; then
    cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.backup.$(date +%Y%m%d_%H%M%S)
    echo "✅ 已备份现有的authorized_keys"
fi

# 检查公钥是否已存在
if grep -q "$PUBLIC_KEY" ~/.ssh/authorized_keys 2>/dev/null; then
    echo "⚠️  该公钥已存在于authorized_keys中"
else
    echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys
    echo "✅ 公钥已添加到authorized_keys"
fi

# 设置正确的权限
chmod 600 ~/.ssh/authorized_keys

# 检查SSH服务配置
echo ""
echo "📋 SSH配置检查："
if grep -q "^PubkeyAuthentication yes" /etc/ssh/sshd_config; then
    echo "✅ 公钥认证已启用"
else
    echo "⚠️  可能需要在/etc/ssh/sshd_config中启用PubkeyAuthentication"
fi

if grep -q "^PasswordAuthentication no" /etc/ssh/sshd_config; then
    echo "✅ 密码认证已禁用（更安全）"
else
    echo "ℹ️  密码认证仍然启用"
fi

echo ""
echo "🎉 设置完成！现在你可以尝试从本地机器SSH连接："
echo "ssh root@$(hostname -I | awk '{print $1}')"