#!/usr/bin/env python
# encoding: utf-8
"""
对微博超话爬虫输出的 JSONL 文件进行去重（基于 mblogid）
"""
import json
import os


def deduplicate_jsonl(input_file, output_file=None):
    """
    对 JSONL 文件进行去重，基于 mblogid 字段
    
    Args:
        input_file: 输入的 JSONL 文件路径
        output_file: 输出的 JSONL 文件路径，如果为 None，则覆盖原文件
    """
    seen_mblogids = set()
    unique_items = []
    duplicate_count = 0
    
    # 读取文件
    with open(input_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                item = json.loads(line)
                mblogid = item.get('mblogid', '')
                
                if mblogid in seen_mblogids:
                    duplicate_count += 1
                    print(f"第 {line_num} 行：发现重复 mblogid: {mblogid}")
                else:
                    seen_mblogids.add(mblogid)
                    unique_items.append(item)
                    
            except json.JSONDecodeError as e:
                print(f"第 {line_num} 行：JSON 解析失败 - {e}")
                continue
    
    # 写入去重后的数据
    if output_file is None:
        output_file = input_file
    
    with open(output_file, 'w', encoding='utf-8') as f:
        for item in unique_items:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
    
    print(f"\n去重完成！")
    print(f"原始数据量：{len(seen_mblogids) + duplicate_count}")
    print(f"重复数据量：{duplicate_count}")
    print(f"去重后数据量：{len(seen_mblogids)}")
    print(f"输出文件：{output_file}")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("用法：python deduplicate.py <input_file> [output_file]")
        print("示例：python deduplicate.py super_topic_direct_spider_20260329155023.jsonl")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(input_file):
        print(f"错误：文件不存在 - {input_file}")
        sys.exit(1)
    
    deduplicate_jsonl(input_file, output_file)
