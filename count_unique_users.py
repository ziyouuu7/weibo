#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
统计 JSONL 文件中所有唯一的 user ID
"""

import json
from collections import Counter

def count_unique_user_ids(file_path):
    unique_ids = set()
    id_counter = Counter()
    total_lines = 0
    valid_lines = 0
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            total_lines += 1
            try:
                data = json.loads(line.strip())
                
                # 提取 user._id
                if 'user' in data and '_id' in data['user']:
                    user_id = data['user']['_id']
                    unique_ids.add(user_id)
                    id_counter[user_id] += 1
                    valid_lines += 1
            except json.JSONDecodeError as e:
                print(f"JSON 解析错误，行号 {total_lines}: {e}")
                continue
    
    return unique_ids, id_counter, total_lines, valid_lines

def main():
    # 文件路径
    file_path = r'C:\Users\liuchengcheng\PycharmProjects\WeiboSpider\output\super_topic_direct_spider_20260527214652.jsonl'
    
    print("=" * 60)
    print("开始分析文件...")
    print("=" * 60)
    
    # 统计唯一 ID
    unique_ids, id_counter, total_lines, valid_lines = count_unique_user_ids(file_path)
    
    # 输出结果
    print(f"\n📊 统计结果:")
    print(f"   总行数：{total_lines}")
    print(f"   有效数据行数：{valid_lines}")
    print(f"   无效/跳过行数：{total_lines - valid_lines}")
    print(f"   唯一 user ID 数量：{len(unique_ids)}")
    
    # 显示出现频率最高的前 10 个用户
    print(f"\n🔝 发帖最多的前 10 个用户:")
    print("-" * 60)
    top_10 = id_counter.most_common(10)
    for rank, (user_id, count) in enumerate(top_10, 1):
        print(f"{rank}. User ID: {user_id} - 发帖数：{count}")
    
    # 显示所有唯一 ID
    print(f"\n📋 所有唯一 user ID 列表:")
    print("-" * 60)
    for idx, user_id in enumerate(sorted(unique_ids), 1):
        print(f"{idx}. {user_id}")
    
    # 统计分析
    print(f"\n📈 分布统计:")
    print("-" * 60)
    single_post_users = sum(1 for count in id_counter.values() if count == 1)
    multi_post_users = len(unique_ids) - single_post_users
    print(f"   只发 1 条帖子的用户数：{single_post_users}")
    print(f"   发多条帖子的用户数：{multi_post_users}")
    if multi_post_users > 0:
        avg_posts = sum(id_counter.values()) / len(unique_ids)
        print(f"   平均每个用户发帖数：{avg_posts:.2f}")
    
    print("=" * 60)
    
    # 保存结果到文件（只包含发过多条帖子的用户）
    output_file = r'C:\Users\liuchengcheng\PycharmProjects\WeiboSpider\output\unique_user_ids_report-0527.txt'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("所有发过多条帖子的用户:\n")
        f.write("-" * 60 + "\n")
        multi_post_users_list = [(uid, count) for uid, count in id_counter.items() if count > 1]
        for idx, (user_id, count) in enumerate(sorted(multi_post_users_list, key=lambda x: x[0]), 1):
            f.write(f"{idx}. {user_id}\n")
        
        f.write("\n\n发帖最多的前 10 个用户:\n")
        f.write("-" * 60 + "\n")
        for rank, (user_id, count) in enumerate(top_10, 1):
            f.write(f"{rank}. User ID: {user_id} - 发帖数：{count}\n")
    
    print(f"\n💾 详细报告已保存到：{output_file}")

if __name__ == "__main__":
    main()
