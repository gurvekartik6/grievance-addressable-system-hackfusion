"""Bounded, metadata-stripped officer photo evidence; never sent to an AI provider."""
import base64
import binascii
from hashlib import sha256
from io import BytesIO
from uuid import uuid4
from fastapi import HTTPException
from backend.app.models.registry import EvidenceRecord

MAX_ENCODED=200000

def sanitize_photo(value, *, max_input=MAX_ENCODED):
    from PIL import Image
    if not isinstance(value,str) or not 0<len(value)<=max_input:
        raise ValueError('Photo size invalid')
    try:
        raw=base64.b64decode(value,validate=True)
        with Image.open(BytesIO(raw),formats=['JPEG','PNG']) as image:
            if image.width<1 or image.height<1 or image.width*image.height>4_000_000 or getattr(image,'n_frames',1)!=1:
                raise ValueError('Invalid photo dimensions')
            image.load()
            image.thumbnail((1000,1000))
            # New RGB image: discard EXIF, comments, profiles and other metadata.
            cleaned=Image.new('RGB',image.size,'white')
            rgb=image.convert('RGB')
            cleaned.paste(rgb)
            # Valid inputs can grow during metadata stripping and JPEG re-encoding.
            for quality in (72, 62, 52, 42):
                out=BytesIO()
                cleaned.save(out,format='JPEG',quality=quality)
                data=out.getvalue()
                if len(data) <= MAX_ENCODED * 3 // 4:
                    break
            else:
                cleaned.thumbnail((320,320))
                out=BytesIO()
                cleaned.save(out,format='JPEG',quality=60)
                data=out.getvalue()
        encoded=base64.b64encode(data).decode('ascii')
        if len(encoded)>MAX_ENCODED:
            raise ValueError('Photo size invalid')
        return encoded,sha256(data).hexdigest()
    except (ValueError,OSError,binascii.Error,Image.DecompressionBombError) as exc:
        raise ValueError('Invalid photo evidence') from exc

async def store_pair(db,g,order_id,actor,before,after):
    import asyncio
    if not before or not after:
        raise HTTPException(422,'Before and after photos must be paired')
    try:
        photos=await asyncio.to_thread(lambda:[sanitize_photo(before),sanitize_photo(after)])
    except ValueError:
        raise HTTPException(422,'Invalid photo evidence') from None
    if photos[0][1]==photos[1][1]:
        raise HTTPException(422,'Before and after photos must differ')
    result={}
    for phase,(encoded,digest) in zip(('before','after'),photos):
        uid=uuid4()
        db.add(EvidenceRecord(id=uid,subject_type='grievance',subject_id=g.id,
            evidence_type='resolution_photo',source_type='OFFICER_UPLOAD',content_hash=digest,
            summary='Officer-reported '+phase+' photograph; not independently verified.',
            provenance={'order_id':str(order_id),'phase':phase,'recorded_by':str(actor.user_id),'image_base64':encoded},
            verification_status='unverified'))
        result[phase+'_id']=str(uid)
    return result
