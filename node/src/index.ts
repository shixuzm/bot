// Node/TypeScript Agent 最小骨架：启动时打印运行时与配置状态。
const config = {
  env: process.env.APP_ENV ?? "development",
  model: process.env.OPENAI_MODEL ?? "(未配置)",
  hasKey: Boolean(process.env.OPENAI_API_KEY),
};

console.log(`env=${config.env} model=${config.model}`);
console.log(config.hasKey ? "OpenAI 客户端可初始化" : "未配置 API Key，填入 .env 后可用");
