"""网易云音乐API模块

提供网易云音乐相关API接口的封装，包括：
- 音乐URL获取
- 歌曲详情获取
- 歌词获取
- 搜索功能
- 歌单和专辑详情
- 二维码登录
"""

import json
import os
import urllib.parse
import time
import re
from http.cookies import SimpleCookie
from random import randrange
from base64 import b64encode
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from hashlib import md5
from enum import Enum

import requests
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def load_env_file(path: str = ".env") -> None:
    """Load simple KEY=VALUE pairs from .env without overriding process env."""
    env_path = Path(path)
    if not env_path.exists():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        return


load_env_file()


class QualityLevel(Enum):
    """音质等级枚举"""
    STANDARD = "standard"      # 标准音质
    EXHIGH = "exhigh"          # 极高音质
    LOSSLESS = "lossless"      # 无损音质
    HIRES = "hires"            # Hi-Res音质
    SKY = "sky"                # 沉浸环绕声
    JYEFFECT = "jyeffect"      # 高清环绕声
    JYMASTER = "jymaster"      # 超清母带
    DOLBY = "dolby"            # 杜比全景声
    VIVID = "vivid"            # 臻音全景声


HIERARCHICAL_QUALITY_RANK = {
    "standard": 0,
    "exhigh": 1,
    "lossless": 2,
    "hires": 3,
    "jymaster": 4,
}

EXACT_FORMAT_QUALITY_LEVELS = {"sky", "jyeffect", "dolby", "vivid"}

QUALITY_ALIASES = {
    "normal": "standard",
    "standard": "standard",
    "sd": "standard",
    "128": "standard",
    "128k": "standard",
    "128kbps": "standard",
    "128000": "standard",
    "128000bps": "standard",
    "high": "exhigh",
    "higher": "exhigh",
    "exhigh": "exhigh",
    "ex-high": "exhigh",
    "hq": "exhigh",
    "192000": "exhigh",
    "192000bps": "exhigh",
    "320": "exhigh",
    "320k": "exhigh",
    "320kbps": "exhigh",
    "320000": "exhigh",
    "320000bps": "exhigh",
    "lossless": "lossless",
    "sq": "lossless",
    "flac": "lossless",
    "999": "lossless",
    "999k": "lossless",
    "999000": "lossless",
    "999000bps": "lossless",
    "1000000": "lossless",
    "1000000bps": "lossless",
    "hires": "hires",
    "hi-res": "hires",
    "hi_res": "hires",
    "hi res": "hires",
    "1999000": "hires",
    "1999000bps": "hires",
    "2000000": "hires",
    "2000000bps": "hires",
    "sky": "sky",
    "immersive": "sky",
    "jyeffect": "jyeffect",
    "jy-effect": "jyeffect",
    "jy_effect": "jyeffect",
    "jymaster": "jymaster",
    "jy-master": "jymaster",
    "jy_master": "jymaster",
    "master": "jymaster",
    "dolby": "dolby",
    "dolby-atmos": "dolby",
    "dolby_atmos": "dolby",
    "dolby atmos": "dolby",
    "vivid": "vivid",
}


def normalize_quality_level(level: Optional[str]) -> str:
    value = str(level or "").strip().lower()
    return QUALITY_ALIASES.get(value, value)


def is_quality_satisfied(requested_level: Optional[str], api_level: Optional[str]) -> bool:
    """Return whether NetEase returned a quality that satisfies the request."""
    requested = normalize_quality_level(requested_level)
    actual = normalize_quality_level(api_level)
    if not requested or not actual:
        return False
    if requested == actual:
        return True
    if requested == "standard" and (actual in HIERARCHICAL_QUALITY_RANK or actual in EXACT_FORMAT_QUALITY_LEVELS):
        return True
    if requested in EXACT_FORMAT_QUALITY_LEVELS or actual in EXACT_FORMAT_QUALITY_LEVELS:
        return False
    if requested in HIERARCHICAL_QUALITY_RANK and actual in HIERARCHICAL_QUALITY_RANK:
        return HIERARCHICAL_QUALITY_RANK[actual] >= HIERARCHICAL_QUALITY_RANK[requested]
    return False


def is_quality_downgraded(requested_level: Optional[str], api_level: Optional[str]) -> bool:
    requested = normalize_quality_level(requested_level)
    actual = normalize_quality_level(api_level)
    return bool(requested and actual and not is_quality_satisfied(requested, actual))


# 常量定义
class APIConstants:
    """API相关常量"""
    AES_KEY = b"e82ckenh8dichen8"
    WEAPI_PRESET_KEY = b"0CoJUm6Qyw8W8jud"
    WEAPI_IV = b"0102030405060708"
    WEAPI_LINUXAPI_KEY = b"rFgB&h#%2?^eDg:Q"
    WEAPI_PUBKEY = "010001"
    WEAPI_MODULUS = (
        "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7"
        "b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280"
        "104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932"
        "575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7"
    )
    WEAPI_SECRET_KEY = "0123456789abcdef"
    USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Safari/537.36 Chrome/91.0.4472.164 NeteaseMusicDesktop/2.10.2.200154'
    REFERER = 'https://music.163.com/'
    ORIGIN = 'https://music.163.com'
    
    # API URLs
    SONG_URL_V1 = "https://interface3.music.163.com/eapi/song/enhance/player/url/v1"
    SONG_URL_WEAPI_V1 = "https://music.163.com/weapi/song/enhance/player/url/v1"
    SONG_DETAIL_V3 = "https://interface3.music.163.com/api/v3/song/detail"
    LYRIC_API = "https://interface3.music.163.com/api/song/lyric"
    SEARCH_API = 'https://music.163.com/api/cloudsearch/pc'
    PLAYLIST_DETAIL_API = 'https://music.163.com/api/v6/playlist/detail'
    ACCOUNT_API = 'https://music.163.com/api/nuser/account/get'
    USER_PLAYLIST_API = 'https://music.163.com/api/user/playlist'
    TOPLIST_DETAIL_API = 'https://music.163.com/api/toplist/detail'
    ALBUM_DETAIL_API = 'https://music.163.com/api/v1/album/'
    ARTIST_TOP_SONGS_API = 'https://music.163.com/api/artist/top/song'
    QR_UNIKEY_API = 'https://interface3.music.163.com/eapi/login/qrcode/unikey'
    QR_LOGIN_API = 'https://interface3.music.163.com/eapi/login/qrcode/client/login'
    QR_UNIKEY_WEAPI = 'https://music.163.com/weapi/login/qrcode/unikey'
    QR_CHECK_WEAPI = 'https://music.163.com/weapi/login/qrcode/client/login'
    
    # 默认配置
    DEFAULT_CONFIG = {
        "os": "pc",
        "appver": "8.9.70",
        "osver": "",
        "deviceId": "pyncm!"
    }
    
    DEFAULT_COOKIES = {
        "os": "pc",
        "appver": "8.9.70",
        "osver": "",
        "deviceId": "pyncm!"
    }


class CryptoUtils:
    """加密工具类"""
    
    @staticmethod
    def hex_digest(data: bytes) -> str:
        """将字节数据转换为十六进制字符串"""
        return "".join([hex(d)[2:].zfill(2) for d in data])
    
    @staticmethod
    def hash_digest(text: str) -> bytes:
        """计算MD5哈希值"""
        return md5(text.encode("utf-8")).digest()
    
    @staticmethod
    def hash_hex_digest(text: str) -> str:
        """计算MD5哈希值并转换为十六进制字符串"""
        return CryptoUtils.hex_digest(CryptoUtils.hash_digest(text))
    
    @staticmethod
    def encrypt_params(url: str, payload: Dict[str, Any], compact_json: bool = True) -> str:
        """加密请求参数"""
        url_path = urllib.parse.urlparse(url).path.replace("/eapi/", "/api/")
        if compact_json:
            payload_text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        else:
            payload_text = json.dumps(payload, ensure_ascii=False)
        digest = CryptoUtils.hash_hex_digest(f"nobody{url_path}use{payload_text}md5forencrypt")
        params = f"{url_path}-36cd479b6b5-{payload_text}-36cd479b6b5-{digest}"
        
        # AES加密
        padder = padding.PKCS7(algorithms.AES(APIConstants.AES_KEY).block_size).padder()
        padded_data = padder.update(params.encode()) + padder.finalize()
        cipher = Cipher(algorithms.AES(APIConstants.AES_KEY), modes.ECB())
        encryptor = cipher.encryptor()
        enc = encryptor.update(padded_data) + encryptor.finalize()
        
        return CryptoUtils.hex_digest(enc)

    @staticmethod
    def aes_cbc_encrypt(text: str, key: bytes) -> str:
        """网易云 weapi AES-CBC 加密。"""
        padder = padding.PKCS7(algorithms.AES(key).block_size).padder()
        padded_data = padder.update(text.encode("utf-8")) + padder.finalize()
        cipher = Cipher(algorithms.AES(key), modes.CBC(APIConstants.WEAPI_IV))
        encryptor = cipher.encryptor()
        encrypted = encryptor.update(padded_data) + encryptor.finalize()
        return b64encode(encrypted).decode("utf-8")

    @staticmethod
    def rsa_encrypt(text: str) -> str:
        """网易云 weapi RSA 加密固定 secretKey。"""
        reversed_text = text[::-1]
        number = pow(
            int(CryptoUtils.hex_digest(reversed_text.encode("utf-8")), 16),
            int(APIConstants.WEAPI_PUBKEY, 16),
            int(APIConstants.WEAPI_MODULUS, 16),
        )
        return format(number, "x").zfill(256)

    @staticmethod
    def weapi_encrypt(payload: Dict[str, Any]) -> Dict[str, str]:
        """生成 weapi 请求所需 params/encSecKey。"""
        payload_text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        first = CryptoUtils.aes_cbc_encrypt(payload_text, APIConstants.WEAPI_PRESET_KEY)
        second = CryptoUtils.aes_cbc_encrypt(first, APIConstants.WEAPI_SECRET_KEY.encode("utf-8"))
        return {
            "params": second,
            "encSecKey": CryptoUtils.rsa_encrypt(APIConstants.WEAPI_SECRET_KEY),
        }


class HTTPClient:
    """HTTP客户端类"""

    @staticmethod
    def build_headers(content_type: bool = True) -> Dict[str, str]:
        """构造网易云请求头，尽量模拟桌面端网页请求。"""
        headers = {
            'User-Agent': APIConstants.USER_AGENT,
            'Referer': APIConstants.REFERER,
            'Origin': APIConstants.ORIGIN,
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        if content_type:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        return headers

    @staticmethod
    def build_cookies(cookies: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """合并默认设备 Cookie 和扫码/手动配置的登录 Cookie。"""
        request_cookies = APIConstants.DEFAULT_COOKIES.copy()
        request_cookies.update({
            str(key).strip(): str(value).strip()
            for key, value in dict(cookies or {}).items()
            if str(key).strip() and str(value).strip()
        })
        return request_cookies
    
    @staticmethod
    def post_request(url: str, params: str, cookies: Dict[str, str]) -> str:
        """发送POST请求并返回文本响应"""
        try:
            response = requests.post(url, headers=HTTPClient.build_headers(), cookies=HTTPClient.build_cookies(cookies), 
                                   data={"params": params}, timeout=30)
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            raise APIException(f"HTTP请求失败: {e}")
    
    @staticmethod
    def post_request_full(url: str, params: str, cookies: Dict[str, str]) -> requests.Response:
        """发送POST请求并返回完整响应对象"""
        try:
            response = requests.post(url, headers=HTTPClient.build_headers(), cookies=HTTPClient.build_cookies(cookies), 
                                   data={"params": params}, timeout=30)
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            raise APIException(f"HTTP请求失败: {e}")

    @staticmethod
    def post_form_request(url: str, data: Dict[str, str], cookies: Dict[str, str]) -> str:
        """发送普通 form POST 请求并返回文本响应。"""
        try:
            response = requests.post(
                url,
                headers=HTTPClient.build_headers(),
                cookies=HTTPClient.build_cookies(cookies),
                data=data,
                timeout=30,
            )
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            raise APIException(f"HTTP请求失败: {e}")


class APIException(Exception):
    """API异常类"""
    pass


class NeteaseAPI:
    """网易云音乐API主类"""
    
    def __init__(self):
        self.http_client = HTTPClient()
        self.crypto_utils = CryptoUtils()

    def _song_url_payloads(self, song_id: int, quality: str) -> List[Tuple[str, Dict[str, Any]]]:
        """生成多个兼容的播放 URL payload，提升真实环境解析成功率。"""
        config = APIConstants.DEFAULT_CONFIG.copy()
        config["requestId"] = str(randrange(20000000, 30000000))

        base_payload = {
            'ids': [song_id],
            'level': quality,
            'encodeType': 'mp4' if quality in {'dolby', 'vivid'} else 'flac',
            'header': json.dumps(config, separators=(",", ":"), ensure_ascii=False),
        }
        if quality == 'sky':
            base_payload['immerseType'] = 'c51'

        fallback_payload = dict(base_payload)
        fallback_payload['ids'] = f'[{song_id}]'
        fallback_payload['encodeType'] = 'aac' if quality in {'standard', 'exhigh'} else fallback_payload['encodeType']

        upstream_config = APIConstants.DEFAULT_CONFIG.copy()
        upstream_config.update({"appver": "", "requestId": config["requestId"]})
        upstream_payload = dict(base_payload)
        upstream_payload["header"] = json.dumps(upstream_config, ensure_ascii=False)

        payloads = [("desktop", base_payload)]
        if fallback_payload != base_payload:
            payloads.append(("legacy_ids", fallback_payload))
        if all(payload != upstream_payload for _, payload in payloads):
            payloads.append(("upstream_compatible", upstream_payload))
        return payloads

    @staticmethod
    def _song_url_has_url(result: Dict[str, Any]) -> bool:
        return bool(result.get('data') and result['data'] and result['data'][0].get('url'))

    @staticmethod
    def _song_url_quality_satisfied(result: Dict[str, Any], quality: str) -> bool:
        if not NeteaseAPI._song_url_has_url(result):
            return False
        api_level = (result.get('data') or [{}])[0].get('level')
        return is_quality_satisfied(quality, api_level)

    @staticmethod
    def _song_url_attempt(
        transport: str,
        variant: str,
        quality: str,
        result: Optional[Dict[str, Any]] = None,
        error: Optional[Exception] = None,
    ) -> Dict[str, Any]:
        data = ((result or {}).get('data') or [{}])[0]
        api_level = data.get('level')
        has_url = bool(data.get('url'))
        return {
            'transport': transport,
            'variant': variant,
            'code': (result or {}).get('code'),
            'has_url': has_url,
            'api_level': api_level,
            'quality_satisfied': bool(has_url and is_quality_satisfied(quality, api_level)),
            'quality_downgraded': bool(has_url and is_quality_downgraded(quality, api_level)),
            'error': str(error) if error else '',
        }

    @staticmethod
    def _attach_song_url_attempts(result: Dict[str, Any], attempts: List[Dict[str, Any]]) -> Dict[str, Any]:
        if isinstance(result, dict) and attempts:
            result.setdefault('parse_attempts', attempts)
        return result

    def _get_song_url_weapi(self, song_id: int, quality: str, cookies: Dict[str, str]) -> Dict[str, Any]:
        payload = {
            'ids': [song_id],
            'level': quality,
            'encodeType': 'mp4' if quality in {'dolby', 'vivid'} else 'flac',
            'csrf_token': cookies.get('__csrf', ''),
        }
        if quality == 'sky':
            payload['immerseType'] = 'c51'

        response_text = self.http_client.post_form_request(
            APIConstants.SONG_URL_WEAPI_V1,
            self.crypto_utils.weapi_encrypt(payload),
            cookies,
        )
        result = json.loads(response_text)
        if result.get('code') != 200:
            raise APIException(f"获取歌曲URL失败: {result.get('message', '未知错误')}")
        return result
    
    def get_song_url(self, song_id: int, quality: str, cookies: Dict[str, str]) -> Dict[str, Any]:
        """获取歌曲播放URL
        
        Args:
            song_id: 歌曲ID
            quality: 音质等级 (standard, exhigh, lossless, hires, sky, jyeffect, jymaster, dolby, vivid)
            cookies: 用户cookies
            
        Returns:
            包含歌曲URL信息的字典
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            quality = normalize_quality_level(quality)
            last_result: Dict[str, Any] = {}
            best_url_result: Dict[str, Any] = {}
            last_error: Optional[Exception] = None
            parse_attempts: List[Dict[str, Any]] = []
            for variant, payload in self._song_url_payloads(song_id, quality):
                try:
                    params = self.crypto_utils.encrypt_params(
                        APIConstants.SONG_URL_V1,
                        payload,
                        compact_json=variant != 'upstream_compatible',
                    )
                    response_text = self.http_client.post_request(APIConstants.SONG_URL_V1, params, cookies)
                    result = json.loads(response_text)
                    if result.get('code') != 200:
                        raise APIException(f"获取歌曲URL失败: {result.get('message', '未知错误')}")
                except (APIException, json.JSONDecodeError) as e:
                    last_error = e
                    parse_attempts.append(self._song_url_attempt('eapi', variant, quality, error=e))
                    continue
                last_result = result
                parse_attempts.append(self._song_url_attempt('eapi', variant, quality, result=result))
                if self._song_url_has_url(result):
                    if self._song_url_quality_satisfied(result, quality):
                        return self._attach_song_url_attempts(result, parse_attempts)
                    if not best_url_result:
                        best_url_result = result

            if quality != 'standard':
                try:
                    weapi_result = self._get_song_url_weapi(song_id, quality, cookies)
                    parse_attempts.append(self._song_url_attempt('weapi', 'web_fallback', quality, result=weapi_result))
                    if self._song_url_has_url(weapi_result) and self._song_url_quality_satisfied(weapi_result, quality):
                        return self._attach_song_url_attempts(weapi_result, parse_attempts)
                    if self._song_url_has_url(weapi_result) and not best_url_result:
                        best_url_result = weapi_result
                    last_result = weapi_result
                except (APIException, json.JSONDecodeError, KeyError) as e:
                    last_error = e
                    parse_attempts.append(self._song_url_attempt('weapi', 'web_fallback', quality, error=e))

            if best_url_result:
                return self._attach_song_url_attempts(best_url_result, parse_attempts)
            if not last_result and last_error:
                raise APIException(str(last_error))
            return self._attach_song_url_attempts(last_result, parse_attempts)
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析响应数据失败: {e}")
    
    def get_song_detail(self, song_id: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """获取歌曲详细信息
        
        Args:
            song_id: 歌曲ID
            
        Returns:
            包含歌曲详细信息的字典
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            data = {'c': json.dumps([{"id": song_id, "v": 0}])}
            response = requests.post(APIConstants.SONG_DETAIL_V3, data=data,
                                     headers=HTTPClient.build_headers(),
                                     cookies=HTTPClient.build_cookies(cookies),
                                     timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取歌曲详情失败: {result.get('message', '未知错误')}")
            
            return result
        except requests.RequestException as e:
            raise APIException(f"获取歌曲详情请求失败: {e}")
        except json.JSONDecodeError as e:
            raise APIException(f"解析歌曲详情响应失败: {e}")
    
    def get_lyric(self, song_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
        """获取歌词信息
        
        Args:
            song_id: 歌曲ID
            cookies: 用户cookies
            
        Returns:
            包含歌词信息的字典
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            data = {
                'id': song_id, 
                'cp': 'false', 
                'tv': '0', 
                'lv': '0', 
                'rv': '0', 
                'kv': '0', 
                'yv': '0', 
                'ytv': '0', 
                'yrv': '0'
            }
            
            response = requests.post(APIConstants.LYRIC_API, data=data, 
                                   headers=HTTPClient.build_headers(),
                                   cookies=HTTPClient.build_cookies(cookies), timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取歌词失败: {result.get('message', '未知错误')}")
            
            return result
        except requests.RequestException as e:
            raise APIException(f"获取歌词请求失败: {e}")
        except json.JSONDecodeError as e:
            raise APIException(f"解析歌词响应失败: {e}")
    
    def search_music(
        self,
        keywords: str,
        cookies: Dict[str, str],
        limit: int = 10,
        search_type: int = 1,
    ) -> List[Dict[str, Any]]:
        """搜索音乐
        
        Args:
            keywords: 搜索关键词
            cookies: 用户cookies
            limit: 返回数量限制
            search_type: 网易云搜索类型，1 歌曲、10 专辑、100 歌手、1000 歌单
            
        Returns:
            歌曲信息列表
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            data = {'s': keywords, 'type': search_type, 'limit': limit}
            response = requests.post(APIConstants.SEARCH_API, data=data, 
                                   headers=HTTPClient.build_headers(),
                                   cookies=HTTPClient.build_cookies(cookies), timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"搜索失败: {result.get('message', '未知错误')}")
            
            search_result = result.get('result', {})
            if search_type == 10:
                return [{
                    'id': item.get('id'),
                    'name': item.get('name', '未知专辑'),
                    'artist': (item.get('artist') or {}).get('name', ''),
                    'artistId': (item.get('artist') or {}).get('id'),
                    'picUrl': item.get('picUrl', ''),
                    'publishTime': item.get('publishTime'),
                    'type': 'album',
                } for item in search_result.get('albums', []) if item.get('id')]
            if search_type == 100:
                return [{
                    'id': item.get('id'),
                    'name': item.get('name', '未知歌手'),
                    'picUrl': item.get('picUrl') or item.get('img1v1Url', ''),
                    'albumSize': item.get('albumSize', 0),
                    'musicSize': item.get('musicSize', 0),
                    'type': 'artist',
                } for item in search_result.get('artists', []) if item.get('id')]
            if search_type == 1000:
                return [{
                    'id': item.get('id'),
                    'name': item.get('name', '未命名歌单'),
                    'creator': (item.get('creator') or {}).get('nickname', ''),
                    'coverImgUrl': item.get('coverImgUrl', ''),
                    'trackCount': item.get('trackCount', 0),
                    'playCount': item.get('playCount', 0),
                    'type': 'playlist',
                } for item in search_result.get('playlists', []) if item.get('id')]

            songs = []
            for item in search_result.get('songs', []):
                album = item.get('al') or {}
                song_info = {
                    'id': item.get('id'),
                    'name': item.get('name', '未知歌曲'),
                    'artists': '/'.join(artist.get('name', '') for artist in item.get('ar', []) if artist.get('name')) or '未知歌手',
                    'artistIds': [artist.get('id') for artist in item.get('ar', []) if artist.get('id')],
                    'albumId': album.get('id'),
                    'album': album.get('name', '未知专辑'),
                    'picUrl': album.get('picUrl', '')
                }
                if song_info['id']:
                    songs.append(song_info)
            
            return songs
        except requests.RequestException as e:
            raise APIException(f"搜索请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析搜索响应失败: {e}")

    def get_account_profile(self, cookies: Dict[str, str]) -> Dict[str, Any]:
        """获取当前登录账号资料，用于登录后拉取自己的歌单。"""
        try:
            response = requests.get(
                APIConstants.ACCOUNT_API,
                headers=HTTPClient.build_headers(content_type=False),
                cookies=HTTPClient.build_cookies(cookies),
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取账号资料失败: {result.get('message', '未知错误')}")
            profile = result.get('profile') or {}
            account = result.get('account') or {}
            user_id = profile.get('userId') or account.get('id') or account.get('userId')
            if not user_id:
                raise APIException("当前 Cookie 未返回网易云账号资料")
            return {
                'userId': user_id,
                'nickname': profile.get('nickname') or account.get('userName') or account.get('nickname', ''),
                'avatarUrl': profile.get('avatarUrl', ''),
                'vipType': profile.get('vipType') if profile.get('vipType') is not None else account.get('vipType'),
                'raw': profile or account,
            }
        except requests.RequestException as e:
            raise APIException(f"获取账号资料请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析账号资料响应失败: {e}")

    def get_user_playlists(
        self,
        uid: int,
        cookies: Dict[str, str],
        limit: int = 30,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """获取用户歌单列表。"""
        try:
            response = requests.get(
                APIConstants.USER_PLAYLIST_API,
                params={'uid': uid, 'limit': limit, 'offset': offset},
                headers=HTTPClient.build_headers(content_type=False),
                cookies=HTTPClient.build_cookies(cookies),
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取用户歌单失败: {result.get('message', '未知错误')}")

            playlists = []
            for item in result.get('playlist', []):
                playlist_id = item.get('id')
                if not playlist_id:
                    continue
                creator = item.get('creator') or {}
                playlists.append({
                    'id': playlist_id,
                    'name': item.get('name', ''),
                    'coverImgUrl': item.get('coverImgUrl', ''),
                    'description': item.get('description', ''),
                    'trackCount': item.get('trackCount', 0),
                    'playCount': item.get('playCount', 0),
                    'subscribed': bool(item.get('subscribed')),
                    'creator': creator.get('nickname', ''),
                    'userId': creator.get('userId') or uid,
                    'privacy': item.get('privacy', 0),
                })

            return {
                'uid': uid,
                'limit': limit,
                'offset': offset,
                'more': bool(result.get('more')),
                'playlistCount': len(playlists),
                'playlists': playlists,
            }
        except requests.RequestException as e:
            raise APIException(f"获取用户歌单请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析用户歌单响应失败: {e}")
    
    def get_playlist_detail(self, playlist_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
        """获取歌单详情
        
        Args:
            playlist_id: 歌单ID
            cookies: 用户cookies
            
        Returns:
            歌单详情信息
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            data = {'id': playlist_id}
            response = requests.post(APIConstants.PLAYLIST_DETAIL_API, data=data, 
                                   headers=HTTPClient.build_headers(),
                                   cookies=HTTPClient.build_cookies(cookies), timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取歌单详情失败: {result.get('message', '未知错误')}")
            
            playlist = result.get('playlist', {})
            info = {
                'id': playlist.get('id'),
                'name': playlist.get('name'),
                'coverImgUrl': playlist.get('coverImgUrl'),
                'creator': playlist.get('creator', {}).get('nickname', ''),
                'trackCount': playlist.get('trackCount'),
                'description': playlist.get('description', ''),
                'tracks': []
            }
            
            # 获取所有trackIds并分批获取详细信息
            track_ids = [str(t.get('id')) for t in playlist.get('trackIds', []) if t.get('id')]
            for i in range(0, len(track_ids), 100):
                batch_ids = track_ids[i:i+100]
                song_data = {'c': json.dumps([{'id': int(sid), 'v': 0} for sid in batch_ids])}
                
                song_resp = requests.post(APIConstants.SONG_DETAIL_V3, data=song_data, 
                                        headers=HTTPClient.build_headers(),
                                        cookies=HTTPClient.build_cookies(cookies), timeout=30)
                song_resp.raise_for_status()
                
                song_result = song_resp.json()
                for song in song_result.get('songs', []):
                    album = song.get('al') or {}
                    info['tracks'].append({
                        'id': song.get('id'),
                        'name': song.get('name', '未知歌曲'),
                        'artists': '/'.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name')) or '未知歌手',
                        'album': album.get('name', '未知专辑'),
                        'picUrl': album.get('picUrl', '')
                    })
            
            return info
        except requests.RequestException as e:
            raise APIException(f"获取歌单详情请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析歌单详情响应失败: {e}")

    def get_toplist(self, cookies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """获取网易云官方榜单列表。"""
        try:
            response = requests.get(
                APIConstants.TOPLIST_DETAIL_API,
                headers=HTTPClient.build_headers(content_type=False),
                cookies=HTTPClient.build_cookies(cookies),
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取榜单列表失败: {result.get('message', '未知错误')}")

            top_lists = []
            for item in result.get('list', []):
                playlist_id = item.get('id')
                if not playlist_id:
                    continue
                top_lists.append({
                    'id': playlist_id,
                    'name': item.get('name', ''),
                    'coverImgUrl': item.get('coverImgUrl', ''),
                    'description': item.get('description', ''),
                    'updateFrequency': item.get('updateFrequency', ''),
                    'trackCount': item.get('trackCount', 0),
                    'tracks': [
                        {
                            'first': track.get('first', ''),
                            'second': track.get('second', ''),
                        }
                        for track in item.get('tracks', [])
                    ],
                })
            return top_lists
        except requests.RequestException as e:
            raise APIException(f"获取榜单列表请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析榜单列表响应失败: {e}")
    
    def get_album_detail(self, album_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
        """获取专辑详情
        
        Args:
            album_id: 专辑ID
            cookies: 用户cookies
            
        Returns:
            专辑详情信息
            
        Raises:
            APIException: API调用失败时抛出
        """
        try:
            url = f'{APIConstants.ALBUM_DETAIL_API}{album_id}'
            response = requests.get(url, headers=HTTPClient.build_headers(content_type=False),
                                    cookies=HTTPClient.build_cookies(cookies), timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取专辑详情失败: {result.get('message', '未知错误')}")
            
            album = result.get('album', {})
            info = {
                'id': album.get('id'),
                'name': album.get('name'),
                'coverImgUrl': self.get_pic_url(album.get('pic')),
                'artist': album.get('artist', {}).get('name', ''),
                'publishTime': album.get('publishTime'),
                'description': album.get('description', ''),
                'songs': []
            }
            
            for song in result.get('songs', []):
                album_info = song.get('al') or {}
                info['songs'].append({
                    'id': song.get('id'),
                    'name': song.get('name', '未知歌曲'),
                    'artists': '/'.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name')) or '未知歌手',
                    'album': album_info.get('name', '未知专辑'),
                    'picUrl': album_info.get('picUrl') or self.get_pic_url(album_info.get('pic'))
                })
            
            return info
        except requests.RequestException as e:
            raise APIException(f"获取专辑详情请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析专辑详情响应失败: {e}")

    def get_artist_top_songs(
        self,
        artist_id: int,
        cookies: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """获取歌手热门歌曲，返回可直接进入播放器队列的歌曲结构。"""
        try:
            response = requests.get(
                APIConstants.ARTIST_TOP_SONGS_API,
                params={'id': artist_id},
                headers=HTTPClient.build_headers(content_type=False),
                cookies=HTTPClient.build_cookies(cookies),
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()
            if result.get('code') != 200:
                raise APIException(f"获取歌手热门歌曲失败: {result.get('message', '未知错误')}")

            artist = result.get('artist') or {}
            songs = []
            for song in result.get('songs', []):
                album = song.get('al') or {}
                songs.append({
                    'id': song.get('id'),
                    'name': song.get('name', '未知歌曲'),
                    'artists': '/'.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name')) or artist.get('name') or '未知歌手',
                    'artistIds': [artist.get('id') for artist in song.get('ar', []) if artist.get('id')],
                    'albumId': album.get('id'),
                    'album': album.get('name', '未知专辑'),
                    'picUrl': album.get('picUrl') or self.get_pic_url(album.get('pic')),
                })
            return {
                'artist': {
                    'id': artist.get('id') or artist_id,
                    'name': artist.get('name', ''),
                    'picUrl': artist.get('picUrl') or artist.get('img1v1Url', ''),
                    'albumSize': artist.get('albumSize', 0),
                    'musicSize': artist.get('musicSize', len(songs)),
                },
                'songs': songs,
                'songCount': len(songs),
            }
        except requests.RequestException as e:
            raise APIException(f"获取歌手热门歌曲请求失败: {e}")
        except (json.JSONDecodeError, KeyError) as e:
            raise APIException(f"解析歌手热门歌曲响应失败: {e}")
    
    def netease_encrypt_id(self, id_str: str) -> str:
        """网易云加密图片ID算法
        
        Args:
            id_str: 图片ID字符串
            
        Returns:
            加密后的字符串
        """
        import base64
        import hashlib
        
        magic = list('3go8&$8*3*3h0k(2)2')
        song_id = list(id_str)
        
        for i in range(len(song_id)):
            song_id[i] = chr(ord(song_id[i]) ^ ord(magic[i % len(magic)]))
        
        m = ''.join(song_id)
        md5_bytes = hashlib.md5(m.encode('utf-8')).digest()
        result = base64.b64encode(md5_bytes).decode('utf-8')
        result = result.replace('/', '_').replace('+', '-')
        
        return result
    
    def get_pic_url(self, pic_id: Optional[int], size: int = 300) -> str:
        """获取网易云加密歌曲/专辑封面直链
        
        Args:
            pic_id: 封面ID
            size: 图片尺寸
            
        Returns:
            图片URL
        """
        if pic_id is None:
            return ''
        
        enc_id = self.netease_encrypt_id(str(pic_id))
        return f'https://p3.music.126.net/{enc_id}/{pic_id}.jpg?param={size}y{size}'


class QRLoginManager:
    """二维码登录管理器"""
    
    def __init__(self):
        self.http_client = HTTPClient()
        self.crypto_utils = CryptoUtils()
    
        self.last_qr_provider = 'eapi'

    def _qr_payload(self, **extra: Any) -> Dict[str, Any]:
        config = APIConstants.DEFAULT_CONFIG.copy()
        config["requestId"] = str(randrange(20000000, 30000000))
        return {
            **extra,
            'header': json.dumps(config, separators=(",", ":"), ensure_ascii=False),
        }

    def _generate_qr_key_eapi(self) -> Optional[str]:
        payload = self._qr_payload(type=1)
        params = self.crypto_utils.encrypt_params(APIConstants.QR_UNIKEY_API, payload)
        response = self.http_client.post_request_full(APIConstants.QR_UNIKEY_API, params, {})
        result = json.loads(response.text)
        if result.get('code') == 200:
            return result.get('unikey') or result.get('data', {}).get('unikey')
        raise APIException(f"Generate QR key failed: {result.get('message', 'unknown error')}")

    def _generate_qr_key_weapi(self) -> Optional[str]:
        payload = {
            'type': 1,
            'csrf_token': ''
        }

        data = self.crypto_utils.weapi_encrypt(payload)
        response = requests.post(
            APIConstants.QR_UNIKEY_WEAPI,
            headers=HTTPClient.build_headers(),
            cookies=HTTPClient.build_cookies(),
            data=data,
            timeout=30,
        )
        response.raise_for_status()

        result = json.loads(response.text)
        if result.get('code') == 200:
            return result.get('unikey') or result.get('data', {}).get('unikey')
        raise APIException(f"Generate QR key failed: {result.get('message', 'unknown error')}")

    def generate_qr_key(self) -> Optional[str]:
        """Generate QR key, preferring the upstream eapi login endpoint."""
        errors = []
        try:
            key = self._generate_qr_key_eapi()
            if key:
                self.last_qr_provider = 'eapi'
                return key
        except (requests.RequestException, json.JSONDecodeError, KeyError, APIException) as e:
            errors.append(f"eapi: {e}")

        try:
            key = self._generate_qr_key_weapi()
            if key:
                self.last_qr_provider = 'weapi'
                return key
            return None
        except requests.RequestException as e:
            errors.append(f"weapi: request failed: {e}")
            raise APIException("; ".join(errors))
        except (json.JSONDecodeError, KeyError) as e:
            errors.append(f"weapi: parse failed: {e}")
            raise APIException("; ".join(errors))
        except APIException as e:
            errors.append(f"weapi: {e}")
            raise APIException("; ".join(errors))
    def create_qr_login(self) -> Dict[str, Any]:
        """创建登录二维码信息。

        Returns:
            包含 success、qr_key、qr_url 的字典。
        """
        try:
            unikey = self.generate_qr_key()
            if not unikey:
                return {'success': False, 'message': '生成二维码 key 失败'}
            return {
                'success': True,
                'qr_key': unikey,
                'qr_provider': self.last_qr_provider,
                'qr_url': f'https://music.163.com/login?codekey={unikey}',
                'app_qr_url': f'orpheus://orpheus/login?codekey={unikey}',
            }
        except Exception as e:
            return {'success': False, 'message': f'创建二维码失败: {e}'}

    @staticmethod
    def _extract_response_cookies(response: requests.Response) -> Dict[str, str]:
        """提取登录响应 Cookie，兼容 requests cookie jar 和合并后的 Set-Cookie 头。"""
        cookie_dict: Dict[str, str] = {}
        for cookie in response.cookies:
            if cookie.name and cookie.value:
                cookie_dict[cookie.name] = cookie.value

        raw_cookie_header = response.headers.get('Set-Cookie', '')
        if not raw_cookie_header:
            return cookie_dict

        parsed = SimpleCookie()
        try:
            parsed.load(raw_cookie_header)
        except Exception:
            parsed = SimpleCookie()
        for key, morsel in parsed.items():
            if key and morsel.value:
                cookie_dict[key] = morsel.value

        # Some adapters expose multiple Set-Cookie values as a comma-joined string.
        # SimpleCookie treats "expires=Wed, ..." poorly, so recover common NetEase keys.
        for key in ('MUSIC_U', '__csrf', 'NMTID', '_ntes_nnid', '_ntes_nuid'):
            if key in cookie_dict:
                continue
            match = re.search(r'(?:^|,\s*|\s)' + re.escape(key) + r'=([^;,]+)', raw_cookie_header)
            if match:
                cookie_dict[key] = match.group(1).strip()
        return cookie_dict
    
    def _check_qr_login_eapi(self, unikey: str) -> Tuple[int, Dict[str, str]]:
        payload = self._qr_payload(key=unikey, type=1)
        params = self.crypto_utils.encrypt_params(APIConstants.QR_LOGIN_API, payload)
        response = self.http_client.post_request_full(APIConstants.QR_LOGIN_API, params, {})
        result = json.loads(response.text)
        cookie_dict = {}

        if result.get('code') == 803:
            cookie_dict = self._extract_response_cookies(response)
            if result.get('cookie'):
                cookie_dict.update(parse_cookie_string(result['cookie']))

        return result.get('code', -1), cookie_dict

    def _check_qr_login_weapi(self, unikey: str) -> Tuple[int, Dict[str, str]]:
        payload = {
            'key': unikey,
            'type': 1,
            'csrf_token': ''
        }

        data = self.crypto_utils.weapi_encrypt(payload)
        response = requests.post(
            APIConstants.QR_CHECK_WEAPI,
            headers=HTTPClient.build_headers(),
            cookies=HTTPClient.build_cookies(),
            data=data,
            timeout=30,
        )
        response.raise_for_status()

        result = json.loads(response.text)
        cookie_dict = {}

        if result.get('code') == 803:
            cookie_dict = self._extract_response_cookies(response)
            if result.get('cookie'):
                cookie_dict.update(parse_cookie_string(result['cookie']))

        return result.get('code', -1), cookie_dict

    def check_qr_login(self, unikey: str, provider: str = 'eapi') -> Tuple[int, Dict[str, str]]:
        """Check QR login status, falling back when one login channel misses cookies."""
        provider = str(provider or 'eapi').strip().lower()
        providers = [provider] if provider in {'eapi', 'weapi'} else ['eapi']
        fallback = 'weapi' if providers[0] == 'eapi' else 'eapi'
        providers.append(fallback)

        best_code = -1
        best_cookies: Dict[str, str] = {}
        errors: List[str] = []
        status_rank = {803: 4, 802: 3, 801: 2, 800: 1}

        for current_provider in providers:
            try:
                if current_provider == 'weapi':
                    code, cookies = self._check_qr_login_weapi(unikey)
                else:
                    code, cookies = self._check_qr_login_eapi(unikey)
            except requests.RequestException as e:
                errors.append(f"{current_provider}: request failed: {e}")
                continue
            except (json.JSONDecodeError, KeyError) as e:
                errors.append(f"{current_provider}: parse failed: {e}")
                continue

            if code == 803 and cookies.get('MUSIC_U'):
                return code, cookies
            if status_rank.get(code, 0) > status_rank.get(best_code, 0):
                best_code, best_cookies = code, cookies

        if best_code != -1:
            return best_code, best_cookies
        raise APIException(f"Check QR login failed: {'; '.join(errors) or 'unknown error'}")

    def qr_login(self) -> Optional[str]:
        """完整的二维码登录流程
        
        Returns:
            成功返回cookie字符串，失败返回None
        """
        try:
            qr_result = self.create_qr_login()
            unikey = qr_result.get('qr_key') if qr_result.get('success') else None
            provider = qr_result.get('qr_provider', 'eapi') if qr_result.get('success') else 'eapi'
            if not unikey:
                return None
            
            while True:
                code, cookies = self.check_qr_login(unikey, provider)
                
                if code == 803:
                    print("\n登录成功！")
                    if 'MUSIC_U' not in cookies:
                        return None
                    cookie_string = '; '.join(f'{key}={value}' for key, value in cookies.items())
                    return f"{cookie_string}; os=pc; appver=8.9.70;"
                elif code == 801:
                    print("\r等待扫码...", end='')
                elif code == 802:
                    print("\r扫码成功，请在手机上确认登录...", end='')
                else:
                    print(f"\n登录失败，错误码：{code}")
                    return None
                
                time.sleep(2)
        except KeyboardInterrupt:
            print("\n用户取消登录")
            return None
        except Exception as e:
            print(f"\n登录过程中发生错误: {e}")
            return None


# 向后兼容的函数接口
def url_v1(song_id: int, level: str, cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取歌曲URL（向后兼容）"""
    api = NeteaseAPI()
    return api.get_song_url(song_id, level, cookies)


def name_v1(song_id: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """获取歌曲详情（向后兼容）"""
    api = NeteaseAPI()
    return api.get_song_detail(song_id, cookies)


def lyric_v1(song_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取歌词（向后兼容）"""
    api = NeteaseAPI()
    return api.get_lyric(song_id, cookies)


def search_music(
    keywords: str,
    cookies: Dict[str, str],
    limit: int = 10,
    search_type: int = 1,
) -> List[Dict[str, Any]]:
    """搜索音乐（向后兼容）"""
    api = NeteaseAPI()
    return api.search_music(keywords, cookies, limit, search_type)


def account_profile(cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取当前登录账号资料（向后兼容）"""
    api = NeteaseAPI()
    return api.get_account_profile(cookies)


def user_playlists(uid: int, cookies: Dict[str, str], limit: int = 30, offset: int = 0) -> Dict[str, Any]:
    """获取用户歌单列表（向后兼容）"""
    api = NeteaseAPI()
    return api.get_user_playlists(uid, cookies, limit, offset)


def playlist_detail(playlist_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取歌单详情（向后兼容）"""
    api = NeteaseAPI()
    return api.get_playlist_detail(playlist_id, cookies)


def toplist_detail(cookies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """获取官方榜单列表（向后兼容）"""
    api = NeteaseAPI()
    return api.get_toplist(cookies)


def album_detail(album_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取专辑详情（向后兼容）"""
    api = NeteaseAPI()
    return api.get_album_detail(album_id, cookies)


def artist_top_songs(artist_id: int, cookies: Dict[str, str]) -> Dict[str, Any]:
    """获取歌手热门歌曲（向后兼容）"""
    api = NeteaseAPI()
    return api.get_artist_top_songs(artist_id, cookies)


def get_pic_url(pic_id: Optional[int], size: int = 300) -> str:
    """获取图片URL（向后兼容）"""
    api = NeteaseAPI()
    return api.get_pic_url(pic_id, size)


def qr_login() -> Optional[str]:
    """二维码登录（向后兼容）"""
    manager = QRLoginManager()
    return manager.qr_login()


# ============ Cookie 工具 ============

DEFAULT_COOKIE_FILE = "runtime/config/cookie.txt"
LEGACY_COOKIE_FILE = "cookie.txt"
PLACEHOLDER_MUSIC_U_PREFIXES = ("mock_",)


def get_cookie_file_path(path: Optional[str] = None) -> str:
    """返回当前 Cookie 文件路径，支持 COOKIE_FILE 环境变量覆盖。

    默认优先使用桌面版 ``runtime/config/cookie.txt``；若该路径没有真实
    ``MUSIC_U``，则兼容上游项目文档中的根目录 ``cookie.txt``。
    """
    if path:
        return path
    env_path = os.getenv("COOKIE_FILE")
    if env_path:
        return env_path

    if _cookie_file_has_real_music_u(DEFAULT_COOKIE_FILE):
        return DEFAULT_COOKIE_FILE
    if _cookie_file_has_real_music_u(LEGACY_COOKIE_FILE):
        return LEGACY_COOKIE_FILE
    return DEFAULT_COOKIE_FILE


def get_cookie_write_file_path(path: Optional[str] = None) -> str:
    """Return where newly verified login cookies should be persisted."""
    if path:
        return path
    env_path = os.getenv("COOKIE_FILE")
    if env_path:
        return env_path
    return DEFAULT_COOKIE_FILE


def _cookie_file_has_real_music_u(path: str) -> bool:
    """Return whether a cookie file contains a non-placeholder MUSIC_U value."""
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            cookies = parse_cookie_string(f.read())
    except OSError:
        return False
    return bool(cookies.get("MUSIC_U")) and not is_placeholder_cookie(cookies)


def load_cookies(path: Optional[str] = None) -> Dict[str, str]:
    """从 cookie.txt 直接读取并解析为 dict

    支持标准 ``NMTID=xxx; _ntes_nnid=xxx; ...`` 格式。
    文件不存在或解析失败返回空 dict（不抛异常，调用方决定如何处理）。
    """
    path = get_cookie_file_path(path)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
    except OSError:
        return {}
    return parse_cookie_string(content)


def is_placeholder_cookie(cookies: Optional[Dict[str, str]]) -> bool:
    """Return whether the cookie is an obvious local test placeholder."""
    music_u = str((cookies or {}).get("MUSIC_U", "")).strip().lower()
    return bool(music_u and music_u.startswith(PLACEHOLDER_MUSIC_U_PREFIXES))


def parse_cookie_string(cookie_string: str) -> Dict[str, str]:
    """把 ``k1=v1; k2=v2`` 格式字符串解析为 dict

    支持 ``;`` 或 ``\\n`` 作为分隔符，也兼容复制出的 ``Cookie: ...`` 请求头。
    """
    def clean_header_value(value: str) -> str:
        return value.strip().rstrip("\\").strip().strip("\"'").strip()

    def extract_set_cookie_pairs(value: str) -> List[str]:
        attribute_names = {
            "domain",
            "expires",
            "httponly",
            "max-age",
            "path",
            "samesite",
            "secure",
        }
        pairs = []
        for segment in re.split(r"[;,]\s*", value):
            segment = clean_header_value(segment)
            if not segment or "=" not in segment:
                continue
            key, raw_value = segment.split("=", 1)
            key = key.strip()
            raw_value = clean_header_value(raw_value)
            if not key or not raw_value or key.lower() in attribute_names:
                continue
            pairs.append(f"{key}={raw_value}")
        return pairs

    cookies: Dict[str, str] = {}
    if not cookie_string:
        return cookies
    cookie_string = str(cookie_string).replace("\r\n", "\n").lstrip("\ufeff").strip()
    if not cookie_string:
        return cookies

    header_cookie_lines = []
    set_cookie_pairs = []
    for line in cookie_string.split("\n"):
        stripped = line.strip()
        set_cookie_match = re.search(r'(?:^|[\s\'"])Set-Cookie\s*:\s*(.+)$', stripped, re.IGNORECASE)
        if set_cookie_match:
            set_cookie_pairs.extend(extract_set_cookie_pairs(set_cookie_match.group(1)))
            continue
        match = re.search(r'(?:^|[\s\'"])Cookie\s*:\s*(.+)$', stripped, re.IGNORECASE)
        if match:
            header_cookie_lines.append(clean_header_value(match.group(1)))
    if header_cookie_lines:
        cookie_string = "; ".join(header_cookie_lines + set_cookie_pairs)
    elif set_cookie_pairs:
        cookie_string = "; ".join(set_cookie_pairs)
    elif cookie_string.lower().startswith("cookie:"):
        cookie_string = clean_header_value(cookie_string.split(":", 1)[1])
    elif cookie_string.lower().startswith("set-cookie:"):
        cookie_string = "; ".join(extract_set_cookie_pairs(cookie_string.split(":", 1)[1]))

    for sep in (";", "\n"):
        if sep in cookie_string:
            pairs = cookie_string.split(sep)
            break
    else:
        pairs = [cookie_string]
    for pair in pairs:
        pair = pair.strip()
        if not pair or "=" not in pair:
            continue
        key, value = pair.split("=", 1)
        key = key.strip()
        value = value.strip().rstrip("\\").strip().strip("\"'")
        if key and value:
            cookies[key] = value
    return cookies


if __name__ == "__main__":
    # 测试代码
    print("网易云音乐API模块")
    print("支持的功能:")
    print("- 歌曲URL获取")
    print("- 歌曲详情获取")
    print("- 歌词获取")
    print("- 音乐搜索")
    print("- 歌单详情")
    print("- 专辑详情")
    print("- 二维码登录")
