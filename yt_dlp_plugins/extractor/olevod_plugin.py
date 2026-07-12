# pylint: disable=abstract-method

import re
from typing import Iterable
from yt_dlp.extractor.common import InfoExtractor


class _ExtInfoExtractor(InfoExtractor):
    def to_screen(self, s: str, *args, **kwargs) -> None:
        # Override to avoid type checking issues with the base class method signature
        super().to_screen(s, *args, **kwargs)  # type: ignore


class OleVodVideoIE(_ExtInfoExtractor):
    _URL_PREFIX = r'https://olevod.com'
    _REL_URL: str = (
        r'/index\.php/vod/play/id/(?P<playlist_id>[^/]+)/sid/(?P<sid>[^/]+)/nid/(?P<id>[^/]+)(?:\.html)'  # type: ignore
    )
    _VALID_URL: str = (
        r'https?://(?:www\.)?olevod\.com/index\.php/vod/play/id/(?P<playlist_id>[^/]+)/sid/(?P<sid>[^/]+)/nid/(?P<id>[^/]+)(?:\.html)'  # type: ignore
    )

    def _real_extract(self, url):
        url_match = self._match_valid_url(url)
        assert url_match is not None, "URL did not match the expected pattern"
        playlist_id = url_match.group('playlist_id')
        assert playlist_id is not None, "playlist_id should not be None"
        sid = url_match.group('sid')
        assert sid is not None, "sid should not be None"
        nid = url_match.group('id')
        assert nid is not None, "nid should not be None"
        self.to_screen(f'[info] playlist_id: {playlist_id}')
        self.to_screen(f'[info] sid: {sid}')
        self.to_screen(f'[info] nid: {nid}')
        display_id = f"{playlist_id}-{sid}-{nid}"
        self.to_screen(f'[info] display_id: {display_id}')
        webpage = self._download_webpage(url, video_id=display_id)

        playlist_title = self._search_regex(
            r'<p[^>]+class="play_vlist_title"[^>]*>([^<]+)</p>',
            string=webpage,
            name='playlist-title'
        ).strip()
        self.to_screen(f'[info] playlist_title: {playlist_title}')

        title = self._search_regex(
            r'<li[^>]+"active conch-02[^"]*"[^>]*><a[^>]*>([^<]+)</a></li>',
            string=webpage,
            name='title'
        ).strip()
        self.to_screen(f'[info] title: {title}')

        player_json = self._search_json(
            start_pattern=r'var player_aaaa\s*=',
            string=webpage,
            name='player-json',
            video_id=display_id,
        )
        self.write_debug(f'[debug] player_json: {player_json}')
        m3u8_url = player_json.get('url')
        if not m3u8_url:
            raise ValueError("M3U8 URL not found in player JSON")
        self.to_screen(f'[info] m3u8_url: {m3u8_url}')

        formats = self._extract_m3u8_formats(
            m3u8_url,
            display_id,
            'mp4',
            'm3u8_native',
            fatal=True,
            m3u8_id='hls',
            note='Downloading m3u8 information',
            errnote='Unable to download m3u8 information'
        )

        return {
            'id': display_id,
            'title': title,
            'formats': formats
        }


class OlevodPlaylistIE(_ExtInfoExtractor):
    _VALID_URL: str = r'https?://(?:www\.)?olevod\.com/index\.php/vod/detail/id/(?P<playlist_id>[^.]+)\.html$'  # type: ignore

    def _find_entries(self, webpage: str, playlist_id: str) -> Iterable[dict]:
        _seen: set[str] = set()
        for url_match in re.finditer(
            OleVodVideoIE._REL_URL,
            webpage
        ):
            rel_url = url_match.group(0)
            if rel_url in _seen:
                continue
            _seen.add(rel_url)
            if url_match.group('playlist_id') != playlist_id:
                continue
            self.to_screen(f'[info] Found {rel_url} in the playlist.')
            yield self.url_result(
                OleVodVideoIE._URL_PREFIX + rel_url,
                playlist_index=url_match.group('id'),
                ie=OleVodVideoIE.ie_key()  # type: ignore
            )

    def _real_extract(self, url):
        url_match = self._match_valid_url(url)
        assert url_match is not None, "URL did not match the expected pattern"
        playlist_id = url_match.group('playlist_id')
        assert playlist_id is not None, "playlist_id should not be None"
        self.to_screen(f'[info] playlist_id: {playlist_id}')
        webpage = self._download_webpage(url, playlist_id)

        playlist_title = self._html_search_regex(
            r'<h2\s+class="title scookie"[^>]*>.*?([^<>]+)</h2>',
            string=webpage,
            name='playlist-title'
        )
        assert playlist_title is not None, "playlist_title should not be None"
        playlist_title = playlist_title.strip()
        self.to_screen(f'[info] playlist_title: {playlist_title}')

        entries = list(self._find_entries(webpage=webpage, playlist_id=playlist_id))
        self.to_screen(f'[info] Found {len(entries)} entries in the playlist.')

        return self.playlist_result(
            entries=entries,
            playlist_id=playlist_id,
            playlist_title=playlist_title
        )
