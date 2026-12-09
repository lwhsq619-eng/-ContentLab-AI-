const ERROR_MESSAGES: Record<string, string> = {
  email_already_registered: "该账号已注册，请直接登录。",
  invalid_credentials: "账号或密码不正确。",
  captcha_invalid: "验证码不正确或已过期，请重新输入。",
  unauthorized: "登录状态已失效，请重新登录。",
  auth_required: "请先登录后再继续。",
  validation_error: "填写内容不符合要求，请检查后重试。",
  insufficient_credits: "点数不足，请先购买点数套餐。",
  product_workflow_not_runnable: "该任务已结束，请重新发起一次生成。",
  product_workflow_failed: "这次生成没有成功，点数已退回，请重新发起。",
  internal_error: "服务出了点小状况，请稍后重试。",
  admin_required: "需要管理员权限才能访问。",
  invalid_admin_invite: "邀请码不正确，请向管理员确认。",
  page_not_found: "商品详情页不存在或已被删除。",
  task_not_found: "任务不存在或已被删除。",
  job_not_found: "任务不存在或已被删除。",
  order_not_found: "订单不存在。",
  order_already_processed: "该订单已处理，请勿重复支付。",
  invalid_payment_outcome: "支付结果参数无效。",
  invalid_package: "请选择有效的点数套餐。",
  unsupported_image_type: "仅支持 JPEG、PNG、WebP 格式的图片。",
  invalid_image_size: "图片大小需在 1 字节到 5 MB 之间。",
  invalid_image_content: "图片内容与文件类型不一致，请重新上传。",
  unsupported_source_type: "参考资料仅支持 TXT、PDF、MP3、WAV、M4A、OGG。",
  invalid_source_size: "参考资料大小需在 1 字节到 10 MB 之间。",
  invalid_source_content: "参考资料内容无法识别，请检查文件是否完整。",
  image_not_found: "图片不存在，请重新上传。",
  no_image_facts: "未能从图片中识别出可用信息，请换一张更清晰的图片。",
  video_not_found: "该任务暂无可下载的视频。",
  video_asset_not_found: "视频不存在或已失效，请重新上传。",
  audio_asset_not_found: "音频不存在或已失效，请重新上传。",
  unsupported_video_type: "只支持 MP4、MOV、WebM 格式的视频。",
  invalid_video_size: "视频大小需在 1 字节到 100 MB 之间。",
  invalid_video_content: "视频文件内容与格式不一致，请重新导出后再传。",
  invalid_video_duration: "视频时长需要 2–60 秒。",
  consent_required: "请先勾选肖像与声音授权，再提交生成。",
  script_required: "文案至少 10 个字。",
  script_mode_unavailable: "当前这条工作流只认音频，请改用「上传音频」。",
  audio_required: "请上传一段音频，或切换到文案模式。",
  task_queue_unavailable: "任务队列暂不可用，已自动退回点数。",
  invalid_idempotency_key: "请求标识过长，请重试。",
  source_not_found: "参考资料不存在，请重新上传。",
  invalid_source_path: "参考资料路径无效。",
};

export function apiErrorMessage(
  payload: { error?: { code?: string; message?: string } } | null | undefined,
  fallback: string,
): string {
  const code = payload?.error?.code;
  if (code && ERROR_MESSAGES[code]) return ERROR_MESSAGES[code];
  return fallback;
}

export function jobStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    queued: "排队中",
    processing: "生成中",
    succeeded: "已完成",
    failed: "生成失败",
    cancelled: "已取消",
  };
  return labels[status] ?? status;
}

export function orderStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: "待支付",
    paid: "已支付",
    failed: "支付失败",
    cancelled: "已取消",
  };
  return labels[status] ?? status;
}

export function ledgerReasonLabel(reason: string): string {
  const labels: Record<string, string> = {
    purchase: "购买点数套餐",
    product_page_generation: "商品详情页生成",
    avatar_generation: "数字人视频生成",
    avatar_demo_refund: "演示模式未出片退回",
    avatar_failure_refund: "生成失败退回",
    avatar_queue_failure_refund: "排队失败退回",
    product_page_failure_refund: "生成失败退回",
    test_cleanup_refund: "测试数据清理退回",
    seed_showcase_credit: "示例数据初始点数",
    seed_recovery_refund: "示例任务点数补偿",
    generation_refund: "生成失败退回",
    refund: "点数退回",
    signup_bonus: "注册赠送",
  };
  return labels[reason] ?? "点数变动";
}

export function themeLabel(theme: string): string {
  const labels: Record<string, string> = {
    sage: "鼠尾草绿",
    amber: "琥珀暖金",
    midnight: "午夜深蓝",
    linen: "亚麻米 · 编辑式",
    journal: "杂志白 · 留白",
    aplus: "深色 A+ 模块",
  };
  return labels[theme] ?? "鼠尾草绿";
}

export function kindLabel(kind: string): string {
  const labels: Record<string, string> = {
    avatar: "数字人口播",
    ai_app: "AI 应用",
    product_page: "商品详情页",
  };
  return labels[kind] ?? kind;
}

export function modeLabel(mode: string): string {
  if (mode === "live") return "真实 AI";
  if (mode === "demo") return "演示";
  return mode;
}

export function packageLabel(id: string): string {
  const labels: Record<string, string> = {
    starter: "入门包",
    creator: "创作者包",
    studio: "工作室包",
  };
  return labels[id] ?? "点数包";
}
