#!/usr/bin/env python
# encoding: utf-8
"""
Author: rightyonghu
Created Time: 2022/10/22
"""
import datetime
import json
import os
import re
from scrapy import Spider, Request
from .common import parse_tweet_info, parse_long_tweet

class TweetSpiderByKeyword(Spider):
    """
    关键词搜索采集
    """
    name = "tweet_spider_by_keyword"
    base_url = "https://s.weibo.com/"

    def start_requests(self):
        """
        爬虫入口
        """
        # 读取 Cookie（与其他爬虫保持一致的方式）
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
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'https://s.weibo.com/',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        }
        
        keywords = ['微博推出首个AI社区']
        start_time = datetime.datetime(year=2026, month=3, day=15, hour=0)
        end_time = datetime.datetime(year=2026, month=4, day=5, hour=23)
        is_split_by_hour = True

        for keyword in keywords:
            if not is_split_by_hour:
                _start_time = start_time.strftime("%Y-%m-%d-%H")
                _end_time = end_time.strftime("%Y-%m-%d-%H")
                url = f"https://s.weibo.com/weibo?q={keyword}&timescope=custom%3A{_start_time}%3A{_end_time}&page=1"
                yield Request(url, callback=self.parse, meta={'keyword': keyword}, headers=headers, cookies=cookies)
            else:
                time_cur = start_time
                while time_cur < end_time:
                    _start_time = time_cur.strftime("%Y-%m-%d-%H")
                    _end_time = (time_cur + datetime.timedelta(hours=1)).strftime("%Y-%m-%d-%H")
                    url = f"https://s.weibo.com/weibo?q={keyword}&timescope=custom%3A{_start_time}%3A{_end_time}&page=1"
                    yield Request(url, callback=self.parse, meta={'keyword': keyword}, headers=headers, cookies=cookies)
                    time_cur = time_cur + datetime.timedelta(hours=1)

    def parse(self, response, **kwargs):
        """
        网页解析
        """
        html = response.text

        if '<p>抱歉，未找到相关结果。</p>' in html:
            self.logger.info(f'未找到搜索结果。url: {response.url}')
            return

        # 使用多种模式提取微博信息
        patterns = [
            r'<div class="from"[^>]*>(.*?)</div>',
            r'data-node="feed_list_media_toSmall"[^>]*>(.*?)</div>',
            r'<div class="content"[^>]*>(.*?)</div>'
        ]
        
        tweets_found = []
        for pattern in patterns:
            tweets_infos = re.findall(pattern, html, re.DOTALL)
            self.logger.info(f'找到 {len(tweets_infos)} 条微博信息')
            if tweets_infos:
                tweets_found.extend(tweets_infos)
        
        if not tweets_found:
            self.logger.warning('未找到微博内容')
            return

        # 处理微博信息，提取 ID
        for tweets_info in tweets_found:
            # 多种 ID 提取方式
            id_patterns = [
                r'weibo\.com/\d+/([^/?"]+)',
                r'mblogid[\'"]?:[\'"]([^\'"]+)',
                r'statuses/show\?id=([^&"\'>]+)'
            ]
            
            tweet_ids = []
            for pattern in id_patterns:
                ids = re.findall(pattern, tweets_info)
                if ids:
                    tweet_ids.extend(ids)
            
            # 去重并请求详情
            for tweet_id in set(tweet_ids):
                url = f"https://weibo.com/ajax/statuses/show?id={tweet_id}"
                yield Request(url, callback=self.parse_tweet, meta=response.meta, priority=10)

        next_page = re.search(r'<a href="(.*?)" class="next">下一页</a>', html)
        if next_page:
            url = "https://s.weibo.com" + next_page.group(1)
            yield Request(url, callback=self.parse, meta=response.meta)

    @staticmethod
    def parse_tweet(response):

        data = json.loads(response.text)
        item = parse_tweet_info(data)
        item['keyword'] = response.meta['keyword']
        if item['isLongText']:
            url = "https://weibo.com/ajax/statuses/longtext?id=" + item['mblogid']
            yield Request(url, callback=parse_long_tweet, meta={'item': item}, priority=20)
        else:
             yield item

