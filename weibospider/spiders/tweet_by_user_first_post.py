#!/usr/bin/env python
# encoding: utf-8
"""
Author: AI Assistant
Created Time: 2026/5/30
Description: 根据用户在超话中的首次发帖时间，爬取该用户前后30天的推文
"""
import datetime
import json
import os
import re

from scrapy import Spider
from scrapy.http import Request
from spiders.common import parse_tweet_info, parse_long_tweet


class TweetSpiderByUserFirstPost(Spider):
    """
    基于用户在超话中首次发帖时间，爬取用户主页前后30天的推文
    """
    name = "tweet_spider_by_user_first_post"
    custom_output_dir = '../output/user_tweets_by_first_post'  # 自定义输出目录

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

        # 从用户首次发帖时间映射文件中读取数据
        user_first_post_file = os.path.join(
            os.path.dirname(__file__), 
            '..', 
            '..', 
            'output', 
            'user_first_post_in_super_topic.txt'
        )
        user_first_post_file = os.path.abspath(user_first_post_file)
        self.logger.info(f"尝试读取文件: {user_first_post_file}")
        
        user_time_pairs = []
        try:
            with open(user_first_post_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    
                    # 解析格式: user_id\tYYYY-MM-DD HH:MM:SS
                    parts = line.split('\t')
                    if len(parts) == 2:
                        user_id = parts[0].strip()
                        first_post_time_str = parts[1].strip()
                        
                        try:
                            first_post_time = datetime.datetime.strptime(
                                first_post_time_str, 
                                "%Y-%m-%d %H:%M:%S"
                            )
                            user_time_pairs.append((user_id, first_post_time))
                        except ValueError as e:
                            self.logger.warning(f"时间解析失败: {line}, 错误: {e}")
            
            if not user_time_pairs:
                self.logger.error("未能从文件中读取到任何用户数据！")
                return
            
            self.logger.info(f"成功从文件读取 {len(user_time_pairs)} 个用户的首次发帖时间")
        except Exception as e:
            self.logger.error(f"读取用户首次发帖时间文件失败：{e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return

        # 为每个用户生成爬取请求
        time_span_days = 28  # 前后各28天
        
        for user_id, first_post_time in user_time_pairs:
            # 计算时间范围
            start_time = first_post_time - datetime.timedelta(days=time_span_days)
            end_time = first_post_time + datetime.timedelta(days=time_span_days)
            
            self.logger.info(
                f"用户 {user_id} 首次发帖时间: {first_post_time}, "
                f"爬取范围: {start_time} 至 {end_time}"
            )
            
            # 构建基础URL
            base_url = f"https://weibo.com/ajax/statuses/searchProfile?uid={user_id}&page=1&hasori=1&hastext=1&haspic=1&hasvideo=1&hasmusic=1&hasret=1"
            
            # 添加时间参数
            url_with_time = (
                f"{base_url}&starttime={int(start_time.timestamp())}"
                f"&endtime={int(end_time.timestamp())}"
            )
            
            yield Request(
                url_with_time, 
                callback=self.parse, 
                meta={
                    'user_id': user_id, 
                    'page_num': 1,
                    'first_post_time': first_post_time.strftime("%Y-%m-%d_%H-%M-%S")
                }, 
                headers=headers, 
                cookies=cookies
            )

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
                # 添加 user_id 和首次发帖时间到 item 中
                item['user_id'] = response.meta['user_id']
                item['first_post_time'] = response.meta['first_post_time']
                
                if item['isLongText']:
                    url = "https://weibo.com/ajax/statuses/longtext?id=" + item['mblogid']
                    yield Request(
                        url, 
                        callback=parse_long_tweet, 
                        meta={'item': item}, 
                        headers=response.request.headers, 
                        cookies=response.request.cookies
                    )
                else:
                    yield item
                    
            # 如果有推文，继续爬取下一页
            if tweets:
                user_id = response.meta['user_id']
                page_num = response.meta['page_num']
                first_post_time = response.meta['first_post_time']
                
                url = response.url.replace(f'page={page_num}', f'page={page_num + 1}')
                yield Request(
                    url, 
                    callback=self.parse, 
                    meta={
                        'user_id': user_id, 
                        'page_num': page_num + 1,
                        'first_post_time': first_post_time
                    }, 
                    headers=response.request.headers, 
                    cookies=response.request.cookies
                )
        except (KeyError, json.JSONDecodeError) as e:
            self.logger.error(f'Error parsing response from {response.url}: {e}')
            self.logger.error(f'Response text: {response.text[:500]}')
