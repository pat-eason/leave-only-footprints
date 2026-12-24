#!/bin/zsh
# Transcripts + metadata + storyboards for the whole catalog, 4 polite partitions. Re-runnable.
cd "$(dirname "$0")/../research/catalog"
cut -f1 videos.tsv > ids.txt; split -n r/4 ids.txt part_ 2>/dev/null || split -l 70 ids.txt part_
for p in part_*; do (
  while read id; do
    [ -s "subs/$id.info.json" ] && ls storyboards/$id.* >/dev/null 2>&1 && continue
    echo "https://www.youtube.com/watch?v=$id"
  done < $p | yt-dlp -a - --ignore-errors -f "sb0/sb1" --write-auto-subs --write-subs --sub-langs "en" --sub-format vtt \
     --write-info-json --sleep-requests 0.5 --sleep-subtitles 1 -o "storyboards/%(id)s.%(ext)s" -o "subtitle:subs/%(id)s.%(ext)s" -o "infojson:subs/%(id)s.%(ext)s" > log_$p.txt 2>&1
) & done; wait; rm -f part_*
echo "transcripts $(ls subs/*.vtt | wc -l) storyboards $(ls storyboards | wc -l)"; grep -h ERROR log_*.txt | cut -c1-160 | sort | uniq -c | sort -rn | head
