for u in /p/karl-poling.html /p/karl-poling /rankings.html /rankings /padel/ /m/ ; do echo "== $u"; curl -sI "https://beyond100tennis.com$u" | grep -iE "^HTTP|^location|x-robots" ; done
curl -s https://beyond100tennis.com/p/karl-poling | grep -oiE '<link rel="canonical"[^>]*>|<meta name="robots"[^>]*>' | head -3
curl -s https://beyond100tennis.com/rankings | grep -oE 'href="/p/[^"]+"' | head -3
curl -s https://beyond100tennis.com/padel/sitemap.xml | grep -c "<loc>"
curl -s https://beyond100tennis.com/robots.txt
