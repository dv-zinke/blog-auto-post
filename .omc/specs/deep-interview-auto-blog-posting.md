# Deep Interview Spec: Automated Travel Blog Posting System

## Metadata
- Interview ID: di-blog-auto-posting-2026
- Rounds: 13
- Final Ambiguity Score: 18%
- Type: greenfield
- Generated: 2026-03-11
- Threshold: 20%
- Status: PASSED

## Clarity Breakdown
| Dimension | Score | Weight | Weighted |
|-----------|-------|--------|----------|
| Goal Clarity | 0.85 | 0.40 | 0.34 |
| Constraint Clarity | 0.80 | 0.30 | 0.24 |
| Success Criteria | 0.80 | 0.30 | 0.24 |
| **Total Clarity** | | | **0.82** |
| **Ambiguity** | | | **0.18** |

## Goal
Build a fully automated travel/hotel blog posting system that:
1. Automatically researches SEO keywords in the travel/hotel niche
2. Generates high-quality travel/hotel content using AI (Gemini Free Tier)
3. Curates external travel information to enrich content
4. Generates AI images for each post
5. Translates content into multiple languages
6. Publishes to Blogger (Google) automatically via API
7. Embeds hotel affiliate links (Booking.com, Agoda, etc.) for monetization
8. Runs daily on a schedule with zero manual intervention

## Constraints
- **Budget**: Zero initial cost — all tools and services must be free tier
- **Tech Stack**: Python (best ecosystem for scraping, SEO, AI integration)
- **AI Model**: Google Gemini Free Tier (1M tokens/day free, sufficient for 5-10 posts)
- **Blog Platform**: Blogger (Google) — free hosting, affiliate-friendly, API supported
- **Image Generation**: Gemini image generation or free Unsplash API
- **Scheduling**: Local cron job (no cloud costs)
- **Monetization**: Hotel affiliate programs (Booking.com, Agoda, Hotels.com) as primary revenue; AdSense as secondary/future option
- **AI Content Risk**: Avoid pure AI-generated spam; curate and enrich content to reduce detection risk
- **Target Audience**: International (English primary, multilingual expansion)
- **Daily Volume**: 5-10 posts per day

## Non-Goals
- Google AdSense as primary revenue (risk of AI content detection and account ban)
- Manual content creation or review workflow
- Native mobile app
- Naver/Tistory (Korean-market platforms)
- Paid hosting or premium AI APIs in initial phase
- Real-time analytics dashboard (v1)

## Acceptance Criteria
- [ ] Full pipeline runs end-to-end: SEO keyword research -> content generation -> image generation -> translation -> Blogger posting
- [ ] 5+ posts automatically published to Blogger daily without errors
- [ ] Each post contains relevant hotel affiliate links (Booking.com/Agoda)
- [ ] Content reads naturally and is useful to human readers (not obvious AI spam)
- [ ] Posts are indexed by Google Search within 1 week
- [ ] System runs for 1 week without manual intervention or errors
- [ ] Multilingual support: at least English + 1 additional language
- [ ] SEO keywords are automatically researched (not manually provided)
- [ ] AI-generated images included in each post
- [ ] All services used are within free tier limits

## Assumptions Exposed & Resolved
| Assumption | Challenge | Resolution |
|------------|-----------|------------|
| AdSense as primary revenue | Google detects AI content and may ban AdSense accounts | Pivoted to hotel affiliate (Booking.com/Agoda) as primary revenue |
| WordPress as platform | WordPress requires hosting costs | Switched to Blogger (Google) — completely free with API |
| Korean market target | User initially didn't specify | Clarified: targeting international (English) audience |
| Niche selection | User was undecided | Settled on travel/hotel niche — natural fit for hotel affiliate revenue |
| Budget for AI | Premium AI APIs cost money | Using Gemini Free Tier (1M tokens/day free) |
| Content quality vs quantity | Could go either way | Chose 5-10 posts/day with adequate quality balance |

## Technical Context

### Architecture Overview
```
[Cron Scheduler] --> [SEO Keyword Researcher]
                          |
                    [Content Generator (Gemini AI)]
                          |
                    [Content Enricher (Web Scraping/Curation)]
                          |
                    [Image Generator (Gemini/Unsplash)]
                          |
                    [Translator (Multi-language)]
                          |
                    [Blogger Publisher (Blogger API v3)]
                          |
                    [Affiliate Link Injector (Booking.com/Agoda)]
```

### Key Technologies
- **Language**: Python 3.11+
- **AI**: Google Gemini API (free tier)
- **Blog API**: Blogger API v3 (Google)
- **SEO**: Google Trends API, free keyword research tools
- **Images**: Gemini image generation / Unsplash API (free)
- **Translation**: Gemini (included in free tier) or Google Translate API
- **Scheduling**: cron (macOS/Linux) or Task Scheduler (Windows)
- **Affiliate**: Booking.com Affiliate Partner Program, Agoda Partners

### Pipeline Stages
1. **SEO Keyword Research**: Discover trending travel keywords with search volume
2. **Content Generation**: AI generates 1000-2000 word travel/hotel articles per keyword
3. **Content Curation**: Enrich with real hotel data, prices, reviews from public sources
4. **Affiliate Link Injection**: Insert Booking.com/Agoda affiliate links for mentioned hotels
5. **Image Generation**: Create or source relevant travel images
6. **Translation**: Translate to target languages (English + others)
7. **Publishing**: Post to Blogger via API with proper formatting, tags, categories
8. **Logging**: Track published posts, errors, and basic metrics

## Ontology (Key Entities)
| Entity | Fields | Relationships |
|--------|--------|---------------|
| Keyword | term, search_volume, competition, language | has many Posts |
| Post | title, content, images, affiliate_links, language, status, published_at | belongs to Keyword, has many AffiliateLinks |
| AffiliateLink | url, provider (booking/agoda), hotel_name, commission_rate | belongs to Post |
| BlogAccount | platform (blogger), api_key, blog_id, url | has many Posts |
| Schedule | frequency, time, posts_per_run, languages | triggers Pipeline |

## Interview Transcript
<details>
<summary>Full Q&A (13 rounds)</summary>

### Round 1
**Q:** 이 시스템이 실제로 하는 핵심 동작은 무엇인가요?
**A:** 1,2번 혼합형 (AI 자동 생성 + 콘텐츠 수집/큐레이션)
**Ambiguity:** 88% (Goal: 0.30, Constraints: 0.00, Criteria: 0.00)

### Round 2
**Q:** 블로그 플랫폼은 어떤 것들을 대상으로 하나요?
**A:** 해외 겨냥할거야
**Ambiguity:** 80% (Goal: 0.45, Constraints: 0.05, Criteria: 0.00)

### Round 3
**Q:** 블로그의 주제/니치는 뭐로 생각하시나요?
**A:** 아직 미정 → 여행/호텔 니치로 결정 (호텔 어필리에이트와 시너지)
**Ambiguity:** 78% (Goal: 0.50, Constraints: 0.05, Criteria: 0.00)

### Round 4
**Q:** 예산은 어느 정도 생각하시나요?
**A:** 초기는 무료로
**Ambiguity:** 72% (Goal: 0.50, Constraints: 0.25, Criteria: 0.00)

### Round 5 (CONTRARIAN MODE)
**Q:** AI 콘텐츠로 애드센스 승인이 어려워지고 있는데, 애드센스가 반드시 필요한가요?
**A:** 몰랐다, 다시 생각해볼게 → 어필리에이트 메인으로 전환
**Ambiguity:** 68% (Goal: 0.55, Constraints: 0.30, Criteria: 0.05)

### Round 6
**Q:** 시스템의 핵심 워크플로우 — 완전 자동 vs 반자동 vs hands-off?
**A:** (A) 완전 자동
**Ambiguity:** 62% (Goal: 0.70, Constraints: 0.30, Criteria: 0.05)

### Round 7 (SIMPLIFIER MODE)
**Q:** 최소 기능 버전(MVP)이 충분한가요?
**A:** 더 많이 필요
**Ambiguity:** 60% (Goal: 0.70, Constraints: 0.35, Criteria: 0.05)

### Round 8
**Q:** MVP 외에 어떤 기능들이 필요한가요?
**A:** SEO 키워드 자동 리서치, AI 이미지 생성, 다국어 지원
**Ambiguity:** 53% (Goal: 0.80, Constraints: 0.45, Criteria: 0.05)

### Round 9
**Q:** 시스템 완성 판단 기준은?
**A:** 완전 자동 포스팅 작동, 실제 수익 발생, 콘텐츠 품질 확인, 전체 파이프라인 작동
**Ambiguity:** 40% (Goal: 0.80, Constraints: 0.45, Criteria: 0.50)

### Round 10
**Q:** 매일 몇 개의 글을 포스팅? 콘텐츠 품질 기준?
**A:** 매일 5-10개, 적당한 품질
**Ambiguity:** 33% (Goal: 0.85, Constraints: 0.45, Criteria: 0.65)

### Round 11
**Q:** 기술스택과 AI 모델 선택?
**A:** 추천에 맡김 → Python + Gemini Free Tier
**Ambiguity:** 26% (Goal: 0.85, Constraints: 0.70, Criteria: 0.65)

### Round 12
**Q:** 워드프레스 호스팅 방식?
**A:** 추천에 맡김 → Blogger (Google) 무료
**Ambiguity:** 23% (Goal: 0.85, Constraints: 0.80, Criteria: 0.65)

### Round 13
**Q:** 첫 1주일 마일스톤?
**A:** 전부 다 (자동 포스팅 + 구글 인덱싱 + 에러 없이 실행)
**Ambiguity:** 18% (Goal: 0.85, Constraints: 0.80, Criteria: 0.80)

</details>
