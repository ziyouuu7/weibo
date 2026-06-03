#!/usr/bin/env python
# encoding: utf-8
"""
Author: nghuyong
Mail: nghuyong@163.com
Created Time: 2020/4/14
"""
import json
import os
from scrapy import Spider
from scrapy.http import Request
from spiders.common import parse_user_info


class UserSpider(Spider):
    """
    微博用户信息爬虫
    """
    name = "user_spider"
    base_url = "https://weibo.cn"

    def start_requests(self):
        """
        爬虫入口
        """
        # 读取 Cookie
        cookie_file = os.path.join(os.path.dirname(__file__), '..', 'cookie.txt')
        cookies = {}
        try:
            with open(cookie_file, 'r', encoding='utf-8') as f:
                cookie_str = f.read().strip()
                if not cookie_str:
                    self.logger.error("cookie.txt 文件为空！")
                    return

                for item in cookie_str.split(';'):
                    item = item.strip()
                    if '=' in item:
                        key, value = item.split('=', 1)
                        cookies[key.strip()] = value.strip()

        except Exception as e:
            self.logger.error(f"读取 Cookie 失败：{e}")
            return
        
        # 从 txt 文件中读取用户 ID
        user_ids_file = os.path.join(os.path.dirname(__file__), '..', '..', 'output', 'unique_user_ids_report-0527.txt')
        user_ids = []
        try:
            with open(user_ids_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # 跳过空行和标题行
                    if not line or line.startswith('所有发过多条帖子的用户') or line.startswith('-'):
                        continue
                    # 提取用户 ID（格式为：序号. 用户ID）
                    if '.' in line:
                        parts = line.split('.', 1)
                        if len(parts) == 2:
                            user_id = parts[1].strip()
                            if user_id:  # 确保不是空字符串
                                user_ids.append(user_id)
            
            if not user_ids:
                self.logger.error("未能从文件中读取到任何用户 ID！")
                return
            
            self.logger.info(f"成功从文件读取 {len(user_ids)} 个用户 ID")
        except Exception as e:
            self.logger.error(f"读取用户 ID 文件失败：{e}")
            return
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
            'Referer': 'https://weibo.com/',
            'Accept': '*/*',
            'X-Requested-With': 'XMLHttpRequest'
        }
        
        urls = [f'https://weibo.com/ajax/profile/info?uid={user_id}' for user_id in user_ids]
        for url in urls:
            yield Request(url, callback=self.parse, headers=headers, cookies=cookies, errback=self.handle_error, dont_filter=True)

    def parse(self, response, **kwargs):
        """
        网页解析
        """
        # 检查是否是 403 错误
        if response.status == 403:
            self.logger.error(f'403 Forbidden for {response.url}')
            self.logger.error(f'Response body: {response.text[:1000]}')
            return
        
        try:
            data = json.loads(response.text)
            if not data.get('data'):
                self.logger.warning(f'No data field in response for {response.url}')
                self.logger.warning(f'Response text: {response.text[:500]}')
                return
            item = parse_user_info(data['data']['user'])
            url = f"https://weibo.com/ajax/profile/detail?uid={item['_id']}"
            yield Request(url, callback=self.parse_detail, meta={'item': item})
        except (KeyError, json.JSONDecodeError) as e:
            self.logger.error(f'Error parsing response from {response.url}: {e}')
            self.logger.error(f'Response text: {response.text[:500]}')

    @staticmethod
    def parse_detail(response):
        """
        解析详细数据
        """
        item = response.meta['item']
        try:
            data = json.loads(response.text)['data']
            item['birthday'] = data.get('birthday', '')
            if 'created_at' not in item:
                item['created_at'] = data.get('created_at', '')
            item['desc_text'] = data.get('desc_text', '')
            item['ip_location'] = data.get('ip_location', '')
            item['sunshine_credit'] = data.get('sunshine_credit', {}).get('level', '')
            item['label_desc'] = [label['name'] for label in data.get('label_desc', [])]
            if 'company' in data:
                item['company'] = data['company']
            if 'education' in data:
                item['education'] = data['education']
            yield item
        except (KeyError, json.JSONDecodeError) as e:
            item['error'] = str(e)
            yield item
    
    def handle_error(self, failure):
        """
        处理请求错误
        """
        self.logger.error(f'Request failed: {failure.request.url}')
        self.logger.error(f'Error: {failure.value}')
        # 记录失败的 URL，可以稍后重试
        with open('failed_urls.txt', 'a', encoding='utf-8') as f:
            f.write(f'{failure.request.url}\n')
