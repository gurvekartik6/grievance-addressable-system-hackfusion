from contextlib import nullcontext
import hashlib
import json
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import (Citizen, User, GrievanceDraft, Grievance, GrievanceCategory, Department,
    GrievanceDepartment, GrievanceStatusHistory, SLARecord, AuditLog, OutboxEvent, IdempotencyRecord)
from backend.app.core.config import settings
from backend.app.domain.grievance import missing_fields, sla_due, validate_transition
from backend.app.agents.assistance import protected_description

def should_queue_citizen_receipt(account, protected: bool) -> bool:
    """Only queue a receipt for a non-protected case and a bound citizen email."""
    return bool(
        not protected
        and settings.live_channels
        and settings.resend_api_key
        and settings.resend_from_email
        and account is not None
        and account.email
    )


def queue_citizen_receipt(db, grievance_id, account, protected: bool) -> bool:
    """Add the privacy-minimal receipt to the caller's grievance transaction."""
    if not should_queue_citizen_receipt(account, protected):
        return False
    from backend.app.services.channel_consent import fingerprint, normalized
    binding = fingerprint('email', normalized('email',account.email))
    if not binding:
        return False
    db.add(OutboxEvent(
        aggre¶»§q«^u¹•É…™Ð¹•áÁ¥É•Í}…Ð€ø¹½Ü¤¤(€€€€€€€€¤¹½É‘•É}‰ä¡É¥•Ù…¹•É…™Ð¹É•…Ñ•‘}…Ð¹‘•ÍŒ ¤°É¥•Ù…¹•É…™Ð¹¥¹‘•ÍŒ ¤¤¹½™™Í•Ð¡½™™Í•Ð¤¹±¥µ¥Ð¡±¥µ¥Ð¤(€€€€€€€É½ÝÌ€ô€¡…Ý…¥ÐÍ•±˜¹‘ˆ¹Í…±…ÉÌ¡Ä¤¤¹…±° ¤(€€€€€€€É•ÑÕÉ¸m‘¥Ð¡Í•±˜¹‘É…™Ñ}Ù¥•Ü¡É½Ü¤°É•…Ñ•‘}…ÐõÉ½Ü¹É•…Ñ•‘}…Ð¹¥Í½™½Éµ…Ð ¤¤™½ÈÉ½Ü¥¸É½ÝÍt((€€€…Íå¹Œ‘•˜É•…Ñ•}‘É…™Ð¡Í•±˜°‘…Ñ„°€¨°ÑÉ…¹Í…Ñ¥½¸õQÉÕ”°­•äõ9½¹”¤è(€€€€€€€™¥•±‘Ì€ô‘…Ñ„¹‘É…™Ñ}™¥•±‘Ì¹µ½‘•±}‘ÕµÀ¡µ½‘”ô©Í½¸œ¤(€€€€€€€…Íå¹ŒÝ¥Ñ €¡Í•±˜¹‘ˆ¹‰•¥¸ ¤¥˜ÑÉ…¹Í…Ñ¥½¸•±Í”¹Õ±±½¹Ñ•áÐ ¤¤è(€€€€€€€€€€€É•½É‘}¥€ô9½¹”(€€€€€€€€€€€¥˜­•ä¥Ì¹½Ð9½¹”è(€€€€€€€€€€€€€€€Í½Á”€ô˜¥Ñ¥é•¸éíÍ•±˜¹ÕÍ•É}¥‘ôé‘É…™Ñ}É•…Ñ”œ(€€€€€€€€€€€€€€€‘¥•ÍÐ€ô¡…Í¡±¥ˆ¹Í¡„ÈÔØ¡©Í½¸¹‘ÕµÁÌ¡‘…Ñ„¹µ½‘•±}‘ÕµÀ¡µ½‘”ô©Í½¸œ¤±Í½ÉÑ}­•åÌõQÉÕ”¤¹•¹½‘” ¤¤¹¡•á‘¥•ÍÐ ¤(€€€€€€€€€€€€€€€ÍÑµÐ€ô¥¹Í•ÉÐ¡%‘•µÁ½Ñ•¹åI•½É¤¹Ù…±Õ•Ì¡Í½Á”õÍ½Á”±¥‘•µÁ½Ñ•¹å}­•äõ­•ä±É•ÅÕ•ÍÑ}¡…Í õ‘¥•ÍÐ±ÍÑ…ÑÕÌô¥¹}ÁÉ½É•ÍÌœ¤¹½¹}½¹™±¥Ñ}‘½}¹½Ñ¡¥¹œ¡¥¹‘•á}•±•µ•¹ÑÌõlÍ½Á”œ°¥‘•µÁ½Ñ•¹å}­•ät¤¹É•ÑÕÉ¹¥¹œ¡%‘•µÁ½Ñ•¹åI•½É¹¥¤(€€€€€€€€€€€€€€€É•½É‘}¥€ô…Ý…¥ÐÍ•±˜¹‘ˆ¹Í…±…È¡ÍÑµÐ¤(€€€€€€€€€€€€€€€¥˜É•½É‘}¥¥Ì9½¹”è(€€€€€€€€€€€€€€€€€€€½±€ô…Ý…¥ÐÍ•±˜¹‘ˆ¹Í…±…È¡Í•±•Ð¡%‘•µÁ½Ñ•¹åI•½É¤¹Ý¡•É”¡%‘•µÁ½Ñ•¹åI•½É¹Í½Á”ôõÍ½Á”±%‘•µÁ½Ñ•¹åI•½É¹¥‘•µÁ½Ñ•¹å}­•äôõ­•ä¤¤(€€€€€€€€€€€€€€€€€€€¥˜½±¥Ì9½¹”½È½±¹É•ÅÕ•ÍÑ}¡…Í „õ‘¥•ÍÐ½È½±¹ÍÑ…ÑÕÌ„ô½µÁ±•Ñ•œ½È½±¹É•Í½ÕÉ•}ÑåÁ”„ôÉ¥•Ù…¹•}‘É…™Ðœ½È½±¹É•Í½ÕÉ•}¥¥Ì9½¹”è(€€€€€€€€€€€€€€€€€€€€€€€É…¥Í”!QQAá•ÁÑ¥½¸ ÐÀä°%‘•µÁ½Ñ•¹ä½¹™±¥Ðœ¤(€€€€€€€€€€€€€€€€€€€€Œ9•Ù•ÈÁ•ÉÍ¥ÍÐ„Í•½¹½Áä½˜½µÁ±…¥¹Ð½¹Ñ•¹ÒÚîÆ­yÖæÖöFVÅöGV×†ÖöFSÒv§6öâr—ÒÂ6÷'Eö¶W—3ÕG'VR’æVæ6öFR‚’’æ†W†F–vW7B‚¢7–æ2v—F‚‡6VÆbæF"æ&Vv–â‚’–bG&ç67F–öâVÇ6RçVÆÆ6öçFW‡B‚’“ ¢2Væ—VR¶W’6W&–Æ—¦W26öæ7W'&VçB&WG&–W2Â–æ6ÇVF–ærF–ffW&VçBG&gG2à¢7F×BÒ–ç6W'B„–FV×÷FVæ7•&V6÷&B’çfÇVW2‡66÷S×66÷RÆ–FV×÷FVæ7•ö¶W“Ö¶W’Ç&WVW7Eö†6ƒÖF–vW7BÇ7FGW3Òv–å÷&öw&W72r’æöåö6öæfÆ–7EöFõöæ÷F†–ær†–æFW…öVÆVÖVçG3Õ²w66÷RrÂv–FV×÷FVæ7•ö¶W’uÒ’ç&WGW&æ–ær„–FV×÷FVæ7•&V6÷&Bæ–B¢&V6÷&Eö–BÒv—B6VÆbæF"ç66Æ"‡7F×B¢–b&V6÷&Eö–B—2æöæS ¢öÆBÒv—B6VÆbæF"ç66Æ"‡6VÆV7B„–FV×÷FVæ7•&V6÷&B’çv†W&R„–FV×÷FVæ7•&V6÷&Bç66÷SÓ×66÷RÄ–FV×÷FVæ7•&V6÷&Bæ–FV×÷FVæ7•ö¶W“ÓÖ¶W’’¢–böÆBç&WVW7Eö†6‚ÒF–vW7B÷"öÆBç7FGW2Òv6ö×ÆWFVBs ¢&—6R…EEW†6WF–öâƒC’Ât–FV×÷FVæ7’6öæfÆ–7Br¢&WGW&âöÆBç&W7öç6U÷6æ6†÷@¢&÷rÒv—B6VÆbæ÷væVEöG&gB†G&gEö–BÂG'VR¢6VÆbæ6†V6µöVF—F&ÆR‡&÷rÂFFæW‡V7FVEöG&gE÷fW'6–öâ¢f–VÆG2Ò²¢§&÷ræG&gE÷–ÆöE²vf–VÆG2uÒÂ¢¦FFæ6öæf—&ÖVEöf–VÆG2æÖöFVÅöGV×†ÖöFSÒv§6öârÆW†6ÇVFU÷Vç6WCÕG'VR—Ð¢–bÖ—76–æuöf–VÆG2†f–VÆG2“ ¢&—6R…EEW†6WF–öâƒC#"Âu&WV—&VBw&–Wfæ6Rf–VÆG2Ö—76–ærr¢6—F—¦VâÒv—B6VÆbç&öf–ÆR‚¢–b6—F—¦Vâ—2æöæS ¢&—6R…EEW†6WF–öâƒC’Ât6ö×ÆWFR6—F—¦Vâ&öf–ÆRf—'7Br¢g&öÒWV–B–×÷'BUT”@¢6FVv÷'•ö–CÕUT”B†f–VÆG5²v6FVv÷'•ö6æF–FFRuÒ¢6FVv÷'’Òv—B;kºwµç]\›˜[[™›ÝXÝY‚ˆ˜Z\ÙH^Ù\[ÛŠK	ÐÛÛ[YHÙXÝ\™[H[ˆHÜ[	ÊBˆ\\Y[H]ØZ]Ù[‹™‹œØØ[\ŠÙ[XÝ
\\Y[
KÚ\™J\\Y[šYOXØ]YÛÜžKœ™\ÜÛœÚX›WÙ\\Y[ÚY
KÚ]Ù›Ü—Ý\]J™XYUYJK™^XÝ][Û—ÛÜ[ÛœÊÜ[]WÙ^\Ý[™ÏUYJJBˆYˆ\\Y[\È›Û™HÜˆ›Ý\\Y[š\×ØXÝ]™N‚ˆ˜Z\ÙH^Ù\[ÛŠK	Ñ\\Y[[˜]˜Z[X›IÊBˆ›ÝÈH]][YK››ÝÊ[Y^›Û™K]ÊBˆžN‚ˆYHHÛWÙYJ›ÝËØ]YÛÜžKœÛWÙ^\ÊBˆ^Ù\˜[YQ\œ›Üˆ\È^Î‚ˆ˜Z\ÙH^Ù\[ÛŠK	ÔÓHÛÛ™šYÝ\˜][Ûˆ[˜]˜Z[X›IÊHœ›ÛH^Âˆœ›ÛH˜XÚÙ[™˜\˜YÙ[Ë›ØØ[Ú[[YÙ[˜ÙH[\ÜX\Ý\—Üš[Üš]Bˆœ›ÛH˜XÚÙ[™˜\˜YÙ[Ëš[ZÙWÚ[È[\Ü™]šY]×Üš[Üš]Bˆ˜\ÙWÜš[Üš]O[X\Ý\—Üš[Üš]JØ]YÛÜžKšY[ÖÉÙ\ØÜš\[Û‰×JBˆš[Üš]O\™]šY]×Üš[Üš]J˜\ÙWÜš[Üš]KšY[ÖÉÙ\ØÜš\[Û‰×K›ÝXÝY\›ÝXÝY
Bˆœ›ÛH˜XÚÙ[™˜\˜YÙ[Ë›ØØ[]WØØ][ÙÈ[\ÜØØ[]WÙ\Ü^Bˆ›Ü›X[^™YÛØØ[]O[ØØ[]WÙ\Ü^JšY[ÖÉÛØØ[]WÜ™Y™\™[˜ÙI×JBˆYˆ›Ý›Ü›X[^™YÛØØ[]HÜˆ[Š›Ü›X[^™YÛØØ[]JOŒL‚ˆ›Ü›X[^™YÛØØ[]OYšY[ÖÉÛØØ[]WÜ™Y™\™[˜ÙI×BˆÈHÜšY]˜[˜ÙJš[Üš]O\š[Üš]KY]]ZY

KX›X×Ü™Y™\™[˜ÙO]]ZY

Kš^Ú]^™[—ÚYXÚ]^™[‹šYØ]YÛÜžWÚYXØ]YÛÜžKšYˆ]OYšY[ÖÉÙ\ØÜš\[Û‰×VÎŒK\ØÜš\[ÛYšY[ÖÉÙ\ØÜš\[Û‰×K[™ÝXYÙO\›ÝË›[™ÝXYí®éÜj×zen',
                        action='community.public_consent_granted',subject_type='grievance',subject_id=g.id))
            self.db.add_all([
                GrievanceDepartment(grievance_id=g.id,department_id=department.id,involvement_type='primary',confirmation_status='suggested'),
                SLARecord(grievance_id=g.id,target_at=due,calculation_snapshot={'sla_days':category.sla_days,'basis':'calendar_days','base_priority':base_priority,'reported_impact_review_priority':priority}),
                GrievanceStatusHistory(grievance_id=g.id,new_status='submitted',changed_by_user_id=self.user_id),
                AuditLog(actor_user_id=self.user_id,actor_type='citizen',action='grievance.submitted',subject_type='grievance',subject_id=g.id),
                OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='grievance.submitted',payload={'grievance_id':str(g.id),'version':1,
                    **({'origin':'exotel'} if external and key.startswith('call:') else
                       {'origin':'offline'} if row.draft_payload.get('offline') else {})}),
            ])
            # Queue a privacy-minimal receipt only for an eligible case and a
            # verified OIDC email already bound to this exact citizen account.
            if settings.live_channels and settings.resend_api_key and settings.resend_from_email:
                account = await self.db.get(User, self.user_id)
                from backend.app.services.channel_consent import allowed
    ¶»§q«^u”¹ÁÕ‰±¥}É•™•É•¹”€ôôÉ•™•É•¹”¤¹±¥µ¥Ð Ä¤(€€€€€€€•±¥˜ÁÉ•™¥à¥Ì¹½Ð9½¹”è(€€€€€€€€€€€€ŒAÉ•™¥àÍÕ•ÍÑ¥½¹ÌÍÑ…äÝ¥Ñ¡¥¸Ñ¡”…ÕÑ¡•¹Ñ¥…Ñ•¥Ñ¥é•¸Ì½Ý¹•ÉÍ¡¥ÀÍ½Á”¸(€€€€€€€€€€€Ä€ôÄ¹Ý¡•É”¡É¥•Ù…¹”¹ÁÕ‰±¥}É•™•É•¹”¹¥±¥­”¡ÁÉ•™¥à€¬€œ”œ¤¤(€€€€€€€€€€€Ä€ôÄ¹½É‘•É}‰ä¡É¥•Ù…¹”¹ÍÕ‰µ¥ÑÑ•‘}…Ð¹‘•ÍŒ ¤°É¥•Ù…¹”¹¥¤¹±¥µ¥Ð¡µ¥¸¡±¥µ¥Ð°€ÄÀÀ¤¤(€€€€€€€•±Í”è(€€€€€€€€€€€Ä€ôÄ¹½É‘•É}‰ä¡É¥•Ù…¹”¹ÍÕ‰µ¥ÑÑ•‘}…Ð¹‘•ÍŒ ¤°É¥•Ù…¹”¹¥¤¹½™™Í•Ð¡½™™Í•Ð¤¹±¥µ¥Ð¡±¥µ¥Ð¤(€€€€€€€É•ÍÕ±ÑÌ€ômt(€€€€€€€™½Èœ°…Ñ•½Éä°‘•Á…ÉÑµ•¹Ð°½™™¥•È¥¸€¡…Ý…¥ÐÍ•±˜¹‘ˆ¹•á•ÕÑ”¡Ä¤¤¹…±° ¤è(€€€€€€€€€€€¡¥‘‘•¸€ô€¡¹½Ð…Ñ•½Éä½Èœ¹¥Í}Í•¹Í¥Ñ¥Ù”½Èœ¹¥‘•¹Ñ¥Ñå}¡¥‘‘•¸½È…Ñ•½Éä¹Í•¹Í¥Ñ¥Ù”(€€€€€€€€€€€€€€€€€€€€€½È…Ñ•½Éä¹¥‘•¹Ñ¥Ñå}¡¥‘¥¹œ½ÈÁÉ½Ñ•Ñ•‘}‘•ÍÉ¥ÁÑ¥½¸¡œ¹‘•ÍÉ¥ÁÑ¥½¸¤¤(€€€€€€€€€€€É•ÍÕ±ÑÌ¹…ÁÁ•¹¡‘¥Ð¡Í•±˜¹É¥•Ù…¹•}Ù¥•Ü¡œ¤°‘•Á…ÉÑµ•¹Ñ}¹…µ”õ‘•Á…ÉÑµ•¹Ð°(€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€…Ñ•½Éå}¹…µ”õ…Ñ•½Éä¹¹…µ”¥˜…Ñ•½Éä•±Í”9½¹”°(€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€ÁÉ¥½É¥Ñäõœ¹ÁÉ¥½É¥Ñä°½™™¥•É}‘•Í¥¹…Ñ¥½¸õ9½¹”¥˜¡¥‘‘•¸•±Í”½™™¥•È¤¤(€€€€€€€¥˜É•™•É•¹”¥Ì¹½Ð9½¹”è(€€€€€€€€€€€¥˜¹½ÐÉ•ÍÕ±ÑÌè(€€€€€€€€€€€€€€€É…¥Í”!QQAá•ÁÑ¥½¸ ÐÀÐ°€É¥•Ù…¹”¹½Ð™½Õ¹œ¤(€€€€€€€€€€€É•ÑÕÉ¸É•ÍÕ±ÑÍlÁt(€€€€€€€É•ÑÕÉ¸É•ÍÕ±ÑÌ(()…Íå¹Œ‘•˜…‘Ù…¹•}•¹É¥¡µ•¹Ð¡Í•ÍÍ¥½¸°É¥•Ù…¹•}¥°•áÁ•Ñ•‘}Ù•ÉÍ¥½¸°Ñ…É•Ð°…Ñ½È¤è(€€€€ˆˆ‰%¹Ñ•É¹…°½µµ…¹½¹±äì¹¼ÁÕ‰±¥Œ‰åÁ…ÍÌ½˜Á½±¥ä½¡Õµ…¸É•Ù¥•Ü¸ˆˆˆ(€€€¥˜…Ñ½È¹ÕÍ•É}¥¥Ì9½¹”½È¹½Ð…Ñ½È¹…±±½ÝÌ É¥•Ù…¹”é•¹É¥ œ¤è(€€€€€€€É…¥Í”!QQAá•ÁÑ¥½¸ ÐÀÌ°€¹É¥¡µ•¹ÐÁ•Éµ¥ÍÍ¥½¸É•ÅÕ¥É•œ¤(€€€…Íå¹ŒÝ¥Ñ ÎÚîÆ­y