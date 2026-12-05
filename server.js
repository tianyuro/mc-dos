const express = require('express');
const cors = require('cors');
const fetch = require('node-fetch');

const app = express();
const PORT = process.env.PORT || 3000;

// 允许所有跨域请求（不然你的网页没法调用它）
app.use(cors());

// 代理接口：/proxy?url=目标链接
app.get('/proxy', async (req, res) => {
    const targetUrl = req.query.url;
    if (!targetUrl) {
        return res.status(400).send('请提供目标 URL，例如: /proxy?url=https://...');
    }

    try {
        // 伪装请求头，防止官方拦截
        const response = await fetch(targetUrl, {
            headers: {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
        });

        // 将官方的响应头直接透传给客户端
        res.setHeader('Content-Type', response.headers.get('content-type'));
        if (response.headers.has('content-length')) {
            res.setHeader('Content-Length', response.headers.get('content-length'));
        }

        // 把数据流推送回去
        response.body.pipe(res);
    } catch (error) {
        console.error('代理出错:', error);
        res.status(500).send('代理请求失败');
    }
});

app.listen(PORT, () => {
    console.log(`大肥鲸代理服务器正在运行，端口: ${PORT}`);
});
