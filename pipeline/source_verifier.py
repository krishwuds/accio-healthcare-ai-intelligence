"""Lightweight source and claim verification helpers."""
import re
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
from config.settings import settings
SOURCE_TAG_RE=re.compile(r"\[Source:\s*(.*?)\s*\|\s*Confidence:\s*(\d+)%\]")
TRUSTED_DOMAINS=("fda.gov","nih.gov","ncbi.nlm.nih.gov","who.int","arxiv.org","sec.gov","clinicaltrials.gov","uspto.gov","patents.google.com")
@dataclass
class VerificationFinding:
    url:str; confidence:float; status:str; issue:str=""; trusted_domain:bool=False
class SourceVerifier:
    def verify_content(self,content:str):
        findings=[]
        for url,conf in SOURCE_TAG_RE.findall(content):
            url=url.strip(); c=int(conf)/100; p=urlparse(url); valid=p.scheme in {'http','https'} and bool(p.netloc); trusted=any(p.netloc.endswith(d) for d in TRUSTED_DOMAINS)
            if not valid: status,issue='fail','Source tag does not contain a valid URL.'
            elif c<settings.confidence_threshold: status,issue='review','Claim is below confidence threshold.'
            elif not trusted: status,issue='review','Source is not from a recognized primary/official domain.'
            else: status,issue='pass',''
            findings.append(VerificationFinding(url,c,status,issue,trusted))
        if not findings: findings.append(VerificationFinding('',0.0,'fail','No [Source: URL | Confidence: X%] tags found.'))
        return [asdict(f) for f in findings]
    def summarize(self,findings):
        return {'total':len(findings),'pass':sum(f['status']=='pass' for f in findings),'review':sum(f['status']=='review' for f in findings),'fail':sum(f['status']=='fail' for f in findings)}
