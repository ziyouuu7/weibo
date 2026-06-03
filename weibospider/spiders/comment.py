#!/usr/bin/env python
# encoding: utf-8
"""
Author: nghuyong
Mail: nghuyong@163.com
Created Time: 2020/4/14
"""
import json
import os
import sys

from scrapy import Spider
from scrapy.http import Request

# 处理相对导入问题：添加父目录到路径
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)
from .common import parse_user_info, parse_time, url_to_mid



class CommentSpider(Spider):
    """
    微博评论数据采集
    """
    name = "comment"

    def start_requests(self):
        """
        爬虫入口
        """
        # 这里tweet_ids可替换成实际待采集的数据
        tweet_ids = self.load_tweet_ids_from_file()

        if not tweet_ids:
            self.logger.warning("未找到有效的tweet_id，请检查文件路径和格式")
            return

        self.logger.info(f"加载了 {len(tweet_ids)} 个tweet_id用于评论爬取")

        for tweet_id in tweet_ids:
            # 如果是纯数字，直接使用；否则才转换
            if tweet_id.isdigit():
                mid = tweet_id
            else:
                mid = url_to_mid(tweet_id)

            url = f"https://weibo.com/ajax/statuses/buildComments?" \
                  f"is_reload=1&id={mid}&is_show_bulletin=2&is_mix=0&count=20"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': 'https://weibo.com/',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'X-Requested-With': 'XMLHttpRequest',
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-origin',
            }

            yield Request(
                url,
                callback=self.parse,
                meta={
                    'source_url': url,
                    'original_tweet_id': tweet_id  # 传递原始tweet_id
                },
                headers=headers
            )

    def load_tweet_ids_from_file(self):
        """
        从JSONL文件中加载tweet_ids
        """
        # 直接使用相对路径
        file_path = os.path.join('..', 'output', 'super_topic_spider_202603250211.jsonl')

        # 转换为绝对路径
        file_path = os.path.abspath(file_path)

        tweet_ids = []

        try:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    for line_num, line in enumerate(f, 1):
                        if line.strip():  # 跳过空行
                            try:
                                data = json.loads(line)
                                if 'mblogid' in data:
                                    tweet_ids.append(str(data['mblogid']))
                                else:
                                    self.logger.warning(f"第{line_num}行缺少'mblogid'字段: {line[:100]}...")
                            except json.JSONDecodeError as e:
                                self.logger.warning(f"第{line_num}行JSON解析失败: {e}")
                self.logger.info(f"成功从文件 {file_path} 读取了 {len(tweet_ids)} 个tweet_id")
            else:
                self.logger.error(f"文件不存在: {file_path}")
                # 回退到默认值
                tweet_ids = ['5250111560745021']
                self.logger.info("使用默认tweet_id进行测试")

        except Exception as e:
            self.logger.error(f"读取文件时发生错误: {e}")
            # 回退到默认值
            tweet_ids = ['5250111560745021']
            self.logger.info("使用默认tweet_id进行测试")

        return tweet_ids

    def parse(self, response, **kwargs):
        data = json.loads(response.text)
        original_tweet_id = response.meta.get('original_tweet_id')

        for comment_info in data['data']:
            item = self.parse_comment(comment_info, original_tweet_id)
            yield item

            # 解析二级评论
            if 'more_info' in comment_info:
                url = f"https://weibo.com/ajax/statuses/buildComments?is_reload=1&id={comment_info['id']}" \
                      f"&is_show_bulletin=2&is_mix=1&fetch_level=1&max_id=0&count=100"
                yield Request(url, callback=self.parse, priority=20)
        if data.get('max_id', 0) != 0 and 'fetch_level=1' not in response.url:
            url = response.meta['source_url'] + '&max_id=' + str(data['max_id'])
            yield Request(url, callback=self.parse, meta=response.meta)

    @staticmethod
    def parse_comment(data, original_tweet_id=None):
        """
        解析comment
        """
        item = dict()
        item['created_at'] = parse_time(data['created_at'])
        item['_id'] = data['id']
        item['like_counts'] = data['like_counts']
        item['ip_location'] = data.get('source', '')
        item['content'] = data['text_raw']
        item['comment_user'] = parse_user_info(data['user'])
        if original_tweet_id:
            item['root_tweet_id'] = original_tweet_id
        if 'reply_comment' in data:
            item['reply_comment'] = {
                '_id': data['reply_comment']['id'],
                'text': data['reply_comment']['text'],
                'user': parse_user_info(data['reply_comment']['user']),
            }
        return item
