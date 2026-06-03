#!/usr/bin/env python
# encoding: utf-8
"""
Author: AI Assistant
Created Time: 2026/5/30
Description: 运行基于用户首次发帖时间的推文爬取任务
"""
import os
import sys
import subprocess


def run_analysis():
    """第一步：分析超话数据，提取用户首次发帖时间"""
    print("=" * 60)
    print("第一步：分析超话数据，提取用户首次发帖时间")
    print("=" * 60)
    
    script_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 
        'spiders', 
        'analyze_user_first_post.py'
    )
    
    result = subprocess.run([sys.executable, script_path], capture_output=False)
    
    if result.returncode != 0:
        print("❌ 分析失败！")
        return False
    
    print("✅ 分析完成！")
    return True


def run_spider():
    """第二步：运行爬虫爬取用户推文"""
    print("\n" + "=" * 60)
    print("第二步：运行爬虫爬取用户推文")
    print("=" * 60)
    
    # 切换到 scrapy.cfg 所在目录
    spider_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(spider_dir)
    
    # 运行 scrapy 爬虫
    cmd = [
        sys.executable, "-m", "scrapy", 
        "crawl", "tweet_spider_by_user_first_post"
    ]
    
    print(f"执行命令: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=False)
    
    if result.returncode != 0:
        print("❌ 爬虫运行失败！")
        return False
    
    print("✅ 爬虫运行完成！")
    return True


if __name__ == '__main__':
    print("开始执行基于用户首次发帖时间的推文爬取任务\n")
    
    # 第一步：分析
    if not run_analysis():
        sys.exit(1)
    
    # 询问是否继续
    choice = input("\n是否继续执行爬虫？(y/n): ").strip().lower()
    if choice != 'y':
        print("已取消")
        sys.exit(0)
    
    # 第二步：爬取
    if not run_spider():
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("所有任务完成！")
    print("=" * 60)
