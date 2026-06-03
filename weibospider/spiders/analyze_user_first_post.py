#!/usr/bin/env python
# encoding: utf-8
"""
Author: AI Assistant
Created Time: 2026/5/30
Description: 分析超话数据，提取每个用户在超话中的首次发帖时间
"""
import json
import os
from collections import defaultdict
from datetime import datetime


def analyze_super_topic_first_post(super_topic_file):
    """
    分析超话数据文件，提取每个用户的首次发帖时间
    
    Args:
        super_topic_file: 超话数据JSONL文件路径
        
    Returns:
        dict: {user_id: first_post_time} 用户ID到首次发帖时间的映射
    """
    user_first_post = {}
    
    print(f"正在分析文件: {super_topic_file}")
    
    with open(super_topic_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            try:
                data = json.loads(line.strip())
                user_id = data.get('user', {}).get('_id')
                created_at = data.get('created_at')
                
                if not user_id or not created_at:
                    continue
                
                # 解析时间字符串 "2026-05-27 20:41:05"
                post_time = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
                
                # 更新用户首次发帖时间（取最早的）
                if user_id not in user_first_post or post_time < user_first_post[user_id]:
                    user_first_post[user_id] = post_time
                    
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                print(f"第 {line_num} 行解析错误: {e}")
                continue
    
    print(f"共分析 {len(user_first_post)} 个用户")
    return user_first_post


def save_user_first_post_mapping(user_first_post, output_file):
    """
    保存用户首次发帖时间映射到文件
    
    Args:
        user_first_post: 用户ID到首次发帖时间的映射
        output_file: 输出文件路径
    """
    with open(output_file, 'w', encoding='utf-8') as f:
        for user_id, first_time in sorted(user_first_post.items(), key=lambda x: x[1]):
            time_str = first_time.strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"{user_id}\t{time_str}\n")
    
    print(f"映射已保存到: {output_file}")


if __name__ == '__main__':
    # 配置路径
    # spiders/ -> weibospider/ -> WeiboSpider/(项目根目录)
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    super_topic_file = os.path.join(project_root, 'output', 'super_topic_direct_spider_20260527214652.jsonl')
    output_file = os.path.join(project_root, 'output', 'user_first_post_in_super_topic.txt')
    
    # 执行分析
    user_first_post = analyze_super_topic_first_post(super_topic_file)
    
    # 保存结果
    save_user_first_post_mapping(user_first_post, output_file)
    
    # 打印统计信息
    if user_first_post:
        earliest = min(user_first_post.values())
        latest = max(user_first_post.values())
        print(f"\n统计信息:")
        print(f"最早发帖时间: {earliest}")
        print(f"最晚发帖时间: {latest}")
        print(f"时间跨度: {(latest - earliest).days} 天")
