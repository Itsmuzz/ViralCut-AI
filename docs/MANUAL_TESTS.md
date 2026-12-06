# Manual test checklist

Mark each when verified in a real browser. Not yet run.

- [ ] Sign in, sign out; refresh keeps session in the same tab
- [ ] Sidebar collapses (desktop) and opens as a drawer (phone)
- [ ] Create project: upload MP4/MOV/MKV/WEBM; progress bar; error on .exe and on oversize file
- [ ] Paste SRT transcript; edit text in Caption Studio; Save; download SRT
- [ ] YouTube Import: valid URL shows title/thumbnail; invalid and private-IP URLs rejected
- [ ] API Manager: add key, Test (valid and invalid key), deactivate, replace key, delete; key never visible after saving
- [ ] AI Models: Fetch models, choose default/fallback/per-task, manual model ID
- [ ] Find clips with a real provider; invalid timestamps listed as rejected; sorting chips work; select clips
- [ ] Editor: video plays, trim sliders, timeline click, aspect/crop/zoom preview, undo/redo, text overlay
- [ ] Render: 9:16, 16:9, 1:1, 4:5 at 720p and 1080p; captions visible; fades audible/visible
- [ ] Hindi / Gujarati / Urdu captions render with correct glyphs (needs Noto fonts on server)
- [ ] Export Center: batch render selected, status updates, MP4 + subtitles download; link fails after expiry
- [ ] Second user cannot see or download the first user's data
- [ ] Layout OK at 360px, 768px, 1280px
