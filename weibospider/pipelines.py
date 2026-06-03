# -*- coding: utf-8 -*-
import datetime
import json
import os.path
import time


class JsonWriterPipeline(object):
    def __init__(self):
        self.files = {}  # 使用字典存储每个user_id对应的文件对象
        self.default_file = None  # 默认文件（用于没有user_id的爬虫）
        self.item_count = 0
        output_dir = '../output'
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            print(f"[Pipeline] 创建输出目录: {output_dir}")

    def process_item(self, item, spider):
        print(f"[Pipeline] 接收到数据项: {type(item)}")
        print(f"[Pipeline] 数据项内容: {dict(item)}")

        # 从item中获取user_id
        user_id = item.get('user_id', None)
        
        # 如果有user_id，则为每个用户创建独立文件
        if user_id:
            # 如果该user_id的文件还未创建，则创建新文件
            if user_id not in self.files:
                now = datetime.datetime.now()
                
                # 检查spider是否有自定义输出目录
                output_dir = getattr(spider, 'custom_output_dir', None) or '../output'
                
                # 确保目录存在
                if not os.path.exists(output_dir):
                    os.makedirs(output_dir)
                    print(f"[Pipeline] 创建自定义输出目录: {output_dir}")
                
                file_name = f"{spider.name}_user_{user_id}_{now.strftime('%Y%m%d%H%M%S')}.jsonl"
                file_path = os.path.join(output_dir, file_name)
                self.files[user_id] = open(file_path, 'wt', encoding='utf-8')
                print(f"[Pipeline] 为用户 {user_id} 创建输出文件: {file_path}")
            
            target_file = self.files[user_id]
            log_msg = f"写入第 {self.item_count} 条数据 (用户: {user_id})"
        else:
            # 如果没有user_id，使用默认文件（保持原有行为）
            if not self.default_file:
                now = datetime.datetime.now()
                file_name = f"{spider.name}_{now.strftime('%Y%m%d%H%M%S')}.jsonl"
                file_path = f'../output/{file_name}'
                self.default_file = open(file_path, 'wt', encoding='utf-8')
                print(f"[Pipeline] 创建默认输出文件: {file_path}")
            
            target_file = self.default_file
            log_msg = f"写入第 {self.item_count} 条数据"

        self.item_count += 1
        item['crawl_time'] = int(time.time())
        line = json.dumps(dict(item), ensure_ascii=False) + "\n"
        target_file.write(line)
        target_file.flush()
        print(f"[Pipeline] {log_msg}")
        return item
    
    def close_spider(self, spider):
        """爬虫关闭时关闭所有文件"""
        # 关闭所有用户文件
        for user_id, file_obj in self.files.items():
            file_obj.close()
            print(f"[Pipeline] 关闭用户 {user_id} 的输出文件")
        
        # 关闭默认文件
        if self.default_file:
            self.default_file.close()
            print(f"[Pipeline] 关闭默认输出文件")
        
        print(f"[Pipeline] 总共写入 {self.item_count} 条数据")
