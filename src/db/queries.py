# Quota limit queries

CHECK_IF_USER_QUOTA_LIMIT_EXISTS = """
SELECT uaq_user_id FROM public.user_ai_quota_doc 
WHERE uaq_user_id = $1
"""

CHECK_IF_USER_QUOTA_LEFT = """
SELECT uaq_used_count, uaq_quota_limit, uaq_username FROM public.user_ai_quota_doc 
WHERE uaq_user_id = $1
  AND uaq_used_count < uaq_quota_limit;
"""

UPDATE_USER_QUOTA_USAGE = """
UPDATE public.user_ai_quota_doc
SET uaq_used_count = uaq_used_count + 1
WHERE uaq_user_id = $1;
"""
