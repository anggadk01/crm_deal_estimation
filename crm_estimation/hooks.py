def post_init_hook(env):
    """Mark the standard "Proposition" stage as a review stage (if it exists)."""
    stage = env.ref('crm.stage_lead3', raise_if_not_found=False)
    if stage:
        stage.is_review_stage = True
