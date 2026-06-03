#!/usr/bin/env python
# encoding: utf-8
"""
Author: nghuyong
Mail: nghuyong@163.com
Created Time: 2020/4/14
"""
import datetime
import json
import os
import re

from scrapy import Spider
from scrapy.http import Request
from spiders.common import parse_tweet_info, parse_long_tweet


class TweetSpiderByUserID(Spider):
    """
    用户推文数据采集
    """
    name = "tweet_spider_by_user_id"
    custom_output_dir = '../output/user_tweets'  # 自定义输出目录，可以修改为其他路径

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

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
            'Referer': 'https://weibo.com/',
            'Accept': '*/*',
            'X-Requested-With': 'XMLHttpRequest'
        }

        # 从 txt 文件中读取用户 ID
        user_ids_file = os.path.join(os.path.dirname(__file__), '..', '..', 'output', 'matched_control_ids.txt')
        # 规范化路径
        user_ids_file = os.path.abspath(user_ids_file)
        self.logger.info(f"尝试读取文件: {user_ids_file}")
        
        user_ids = []
        try:
            with open(user_ids_file, 'r', encoding='utf-8') as f:
                in_users_section = False
                for line in f:
                    line = line.strip()
                    # 跳过空行
                    if not line:
                        continue
                    # 检测是否进入用户ID列表部分
                    if line.startswith('所有唯一 user ID:'):
                        in_users_section = True
                        continue
                    # 如果已经进入用户ID区域，遇到新的章节标题则停止读取
                    if in_users_section and line.startswith('发帖最多的前'):
                        break
                    # 提取用户 ID（格式为：序号. 用户ID）
                    if in_users_section and '.' in line:
                        match = re.match(r'^\d+\.\s+(\d+)$', line)
                        if match:
                            user_id = match.group(1)
                            user_ids.append(user_id)
            
            if not user_ids:
                self.logger.error("未能从文件中读取到任何用户 ID！")
                return
            
            self.logger.info(f"成功从文件读取 {len(user_ids)} 个用户 ID")
        except Exception as e:
            self.logger.error(f"读取用户 ID 文件失败：{e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return
        # 这里的时间替换成实际需要的时间段，如果要采集用户全部推文 is_crawl_specific_time_span 设置为False
        is_crawl_specific_time_span = True
        start_time = datetime.datetime(year=2026, month=3, day=6)
        end_time = datetime.datetime(year=2026, month=4, day=3)
        
        for user_id in user_ids:
            url = f"https://weibo.com/ajax/statuses/searchProfile?uid={user_id}&page=1&hasori=1&hastext=1&haspic=1&hasvideo=1&hasmusic=1&hasret=1"
            if not is_crawl_specific_time_span:
                yield Request(url, callback=self.parse, meta={'user_id': user_id, 'page_num': 1}, headers=headers, cookies=cookies)
            else:
                # 切分成10天进行
                tmp_start_time = start_time
                while tmp_start_time <= end_time:
                    tmp_end_time = tmp_start_time + datetime.timedelta(days=10)
                    tmp_end_time = min(tmp_end_time, end_time)
                    tmp_url = url + f'&starttime={int(tmp_start_time.timestamp())}&endtime={int(tmp_end_time.timestamp())}'
                    yield Request(tmp_url, callback=self.parse, meta={'user_id': user_id, 'page_num': 1}, headers=headers, cookies=cookies)
                    tmp_start_time = tmp_end_time + datetime.timedelta(days=1)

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
            if not data.get('data') or not data['data'].get('list'):
                self.logger.warning(f'No data or list in response for {response.url}')
                self.logger.warning(f'Response text: {response.text[:500]}')
                return
            tweets = data['data']['list']
            for tweet in tweets:
                item = parse_tweet_info(tweet)
                del item['user']
                # 添加 user_id 到 item 中，用于文件命名
                item['user_id'] = response.meta['user_id']
                if item['isLongText']:
                    url = "https://weibo.com/ajax/statuses/longtext?id=" + item['mblogid']
                    yield Request(url, callback=parse_long_tweet, meta={'item': item}, headers=response.request.headers, cookies=response.request.cookies)
                else:
                    yield item
            if tweets:
                user_id, page_num = response.meta['user_id'], response.meta['page_num']
                url = response.url.replace(f'page={page_num}', f'page={page_num + 1}')
                yield Request(url, callback=self.parse, meta={'user_id': user_id, 'page_num': page_num + 1}, headers=response.request.headers, cookies=response.request.cookies)
        except (KeyError, json.JSONDecodeError) as e:
            self.logger.error(f'Error parsing response from {response.url}: {e}')
            self.logger.error(f'Response text: {response.text[:500]}')
