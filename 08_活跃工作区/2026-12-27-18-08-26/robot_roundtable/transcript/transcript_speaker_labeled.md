# 圆桌对谈全文（按发言人与时间轴整理）

- 视频：《“世界模型may work、WAM不work”？ 硅谷聊机器人的下一步｜硅谷101年度线下大会》
- 总时长：42:17（2537 秒），语音转写共 282 个片段，按说话人合并为 69 段

> 说明：本稿由语音识别（ASR）自动转写并按说话人编号归并；已对明显的人名/术语误识别做统一校正（如 Skild AI、PrismaX、World Action Model、VLA、Haozhi Qi、Junwu Zhang 等），原始逐字稿见 `transcript_raw.txt`。

**[00:00–00:58] 中文旁白（视频开场导语）**

最近，机器人行业正在经历新一轮技术范式的变化， 从 VLA到世界模型 world model再到世界动作模型 WAM 机器人正在探索如何更好地理解物理世界， 并在其中采取行动。与此同时， 以 astra为代表的通用大模型也在展现出越来越强的机器人智能对专用机器人模型形成挑战， 而通用人工智能和具身智能之间的边界正在变得模糊， 这也带来了几个值得讨论的问题啊。 当智能逐渐成为一种通用能力机器人公司真正的护城河在哪里？ 是模型，数据，硬件还是场景与规模化的部署能力呢？ 面对基础模型公司的入局，机器人公司应该继续全栈自研， 还是重新思考自己的技术路线和产业定位呢？ 在硅谷幺零幺的 alignment二零二六年度科技大会上， 我们与硅谷的几家前沿机器人公司来聊一聊这个行业的下一步以及未来产业价值将如何重新分配。

**[00:59–02:18] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

All right. Thank you, Chen. How's everyone doing this afternoon good？ Yeah, hope we can bring some more energy into this into this audience. I think for robotics, it's a very interesting time. I am a robotics engineer at Blue River, and my name is Junwu Zhang. When I first started working in robotics, I remember robotics is still called robotics, right? It's called industrial robot. Back then last year, I've heard names like, you know, embodied intelligence and now it's called Physical AI and AI in the physical world, so there are so many buzzwords, but I guess jokes aside us, calling it AI and intelligence really reflects our hope that maybe one day robots can be as easy to use in our life just as ChatGPT, maybe right? Because that's the AI that we know today. But has robotics really scaled to that point? I'm sure that's what folks here are also curious about, right? Is this all just the hype, or are we actually getting closer to the generalization of robotics? Well, today, we're really lucky to have three guests on three different aspects of that. Discussion from data model and dexterous manipulation. I will tie it all back to scaling at the end, so why don't we all do a quick introduction and I'm also wondering what motivates you, what motivates your work？

**[02:18–02:56] Bayley Wang｜PrismaX 联合创始人 & CEO**

Good to be here, my name is Bayley, I'm the CEO and co-founder of PrismaX. PrismaX is a comprehensive service provider for Physical AI all the way from high quality teleoperated data collection to real world deployment about myself. I guess I used to be a researcher at MIT. I was lucky enough to work on one of the foundational projects of this new new robotics, new Physical AI, the MIT Cheetah 3 and mini Cheetah projects, which sort of defined the modern QDD actuator, and it's been really exciting to see the space grow from this weird academic niche of people trying to get robot dogs to do backflips to something which is a serious multi billion, multi multi trillion dollar venture backed industry.

**[02:57–02:57] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah.

**[02:58–02:58] Bayley Wang｜PrismaX 联合创始人 & CEO**

很好吃。

**[02:59–03:46] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Hello, I'm very excited to be here. My name is Haozhi Qi and I'm a researcher at Amazon FAR and I'm also a faculty members in University of Chicago. So my research is really focuses on how can we make robot hands as dexterous and as efficient as our human hands, and there are something I think none of us notice. That is how capable of our hands when we do different household task, we do whatever task we interact with the objects or in our environment. There are lots of unconscious movements that is very hard to code or hard to reason about, and my research is really trying to combining the AI techniques versus our hardwares and to achieve these capabilities.

**[03:47–04:18] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

So I'm Jiachen Zhu. I am currently a researcher at Skild AI, so I'm mostly doing robot model per training. So the goal, our ultimate goal, is just to train the best robot model that it doesn't require much of post training or much of adjustment for to adapt to a new task so that I did my Phd on computer vision, so I did a lot of research on VLM, all the related topic, so I'm really excited to be here.

**[04:18–05:02] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, thank you, Jiachen, for today, let's we'll definitely welcome to have some hot takes and some some fun ideas. Let's get started with data, right? And and Bayley, I'm really intrigued by the model of PrismaX as a whole service provider. From the data perspective, you seem to focus, focus a lot on the data quality, right, and you have people taking human centric videos and tell the operation data. But on the other hand, if we look back in LLMs when they really explode and scaled, they were taking an Internet scale of data where there could be good quality data and there could be some bad, messy stuff. So I'm curious, does the pursuit of that really high quality data? Will that go against of scaling robotics in a sense？

**[05:03–07:45] Bayley Wang｜PrismaX 联合创始人 & CEO**

So I think the history of LLMs is interesting, right? We initially got the first breakthrough by scaling the pre training data and basically nothing else and discovered emergent behavior. But the reason we had to scale that data and scale the models was because of the initial data distribution. If you look at the earliest work from 2020 220 23 from folks like Detmers, you'll see that there is significant changes in how the model fits on the common crawl at about 6 billion parameters, and that just sort of set a lower bound for everything. But as we were able to have more control on the data, we were able to scale those models down a lot. For example, a modern 3 billion parameter model probably outperforms the original ChatGPT-3 for most useful tasks simply because we have much better control over the data. And furthermore, for modern frontier models, it's no longer the case that the bulk of the training corpus is, in fact, the common crawl data. I would argue that as the Internet becomes more and more AI generated web crawls become. Less and less useful for model pre training, and we're seeing a lot more very targeted, either data curation data generation, you're seeing anthropic buy books by the ton, scanning them and using them to do training. You're seeing billions of dollars get spent from get spent from companies like Mercor or on generating post training data annotations, Rl environments to be able to make these models better. So I think if you look in the long term, useful scaling like things models being able to do, things in the real world are driven by expensive, high quality data. And I think for robotics, that's very important because the accuracy requirements for something that interacts with the real world are definitely going to be much higher than for something which is able to operate in something like a digital sandbox, right? And I think as far as actually scaling the model goes, I think that's another interesting point. I was on a panel with someone from Agility Robotics yesterday for tech week, and he pointed out that, look, we have a robot, it has a fixed thermal budget, it's got a fixed size fixed budget, fixed cost, and it doesn't really matter how amazing your foundation model is to run on our product, your model has to fit inside the robot, because that's how we sell these machines. And if you look at all of these other hardware products from all of these, all of these humanoid vendors, all of these integrators, by and large, they all target the model running on the machine, they're being deployed in locations where you might not have perfect Internet cloud infrastructure for robotics inference is really expensive, and because of that, the size of the model is capped and because the size of the model is capped, the amount of data the model can fit to is also capped. So arguably you're better off having less very high quality data in order to make a smaller model smart rather than try to train on this large internet scale corpus. And I'll pass it on to the other folks.

**[07:45–07:56] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

No, yeah, but that's a good. That's a great point cause I work in tractors and like you know, tractors running in the field, we have to deal with very slow internet, right? So that is a yeah, I think that's a that's a very good point.

**[07:55–08:08] Bayley Wang｜PrismaX 联合创始人 & CEO**

Yeah, to anyone who says that you can do inference in the cloud, tell me the last time you like had a day of zoom calls and you didn't get a single glitch. That's what you need for your robot cloud connected robot to work because that that glitch means the robot loses its brain for a couple of seconds.

**[08:09–08:43] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, yeah, that's that's yeah, really, really great insights and we're gonna touch on model in a bit as well. But for now, continue on the on the data point, Jiachen, I'm wondering, you know, in the skilled, blog Skild mission that different modalities of data were used like human human data, there are video, there are UMI data, also tele operation simulation, and all kind. So it doesn't really say which kind of data will skill the best if there's no clear winner today in your prediction in the future, which type of data will scale more and which type might be more difficult to scale？

**[08:43–10:30] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

At the scale, we definitely, we actually don't care much about the data type. We we basically buy any kind of data like we want, and we like it's all deciding it's really just a cost and benefit. We get a fixed amount budget, which kind of data we buy and we could improve the model the best. I think there's a like one. One thing I would say is, there's kind of like more like a paradigm shift when like one half years ago, when I started working on those VLA models or like those robot models, the quality are really important. You will see, like most people when they release model, they use a lot of teleoperation data, they use really high quality UMI data. I think the reason is at that time, the training are quite weak. When you hope to do something useful, it's much better to overfit for particular task. So at that time, data quality is a lot more important, and one and a half years later, we have a much bigger data set and all the model get even better. So in this case, we start to find that it's not enough to overfit one couple particular scenarios you want at least to generalize more scenario so, and now you need more diverse data. So when you talking about diversity scaling, now you start to have some Youtube video with human interaction, or you have a egocentric video, those video with more diversity, but probably more gap between data and robot. Now, those data become more important now, so I feel like in the long run, clearly, diversity will be more and more important than quality. So I feel we probably more on the side of to scaling up the Internet video or scaling up the egocentric Yeah.

**[10:30–10:35] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

That's cool. I I love. We already have like kind of a slight difference between the diversity and.

**[10:34–11:30] Bayley Wang｜PrismaX 联合创始人 & CEO**

Yeah, I mean, I I actually sort of agree with what the guys at Skild are doing. I think this pre training is a lot more interesting of a concept this year than it was last year for physical A and this idea of separating the vision prior from the actual like fine grain actions you're using for deployment has become more and more interesting, right? DINO is also a pretty famous proponent of this concept where you train a large backbone on sloppy data, the actions are crap, but through it the model, the model is able to learn a lot of semantics about what the world looks like and then you hope to be able to not have to say cover every task or every lighting condition during mid and post training when you actually roll out. I think it's a good idea, and honestly, I think it's the purpose of the backbone is to be able to grant robustness and reduce the amount of mid training data you have to do, otherwise you're just otherwise you just use ACT for everything If you didn't care about things like changing backgrounds, changing lighting conditions, but ACT is too small and really it makes sense to.

**[11:30–11:39] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, and we'll get to training a model side in a bit, but I know how. It also has some really great insights. Yeah, what are your thoughts on the data aspect as you're working on tactile hands？

**[11:40–13:24] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

So my research is really focuses on using how to enable dexterous hand to do different things, and I think when we consider research topics or some task we want to do, we usually also consider from the what kind of capability we want to build into these models. I think in the field, people have reached an agreement that we need to utilize or leverage different kind of resources, different kind of source of data, they might have different qualities, but their price also be different. So for example, if we want to doing the pre training, we want to build the capability of general understanding, maybe the physics and semantics into the model. And in this case, we would leverage a large amount of diverse data either using world models or some general, just action prediction, pre training to get that. And gradually, after the model acquires these kind of knowledges, we then need them to have very precise interactions. I think in this case, we inevitably need some real world interactions. So these interactions not only means you need to collect the real robot data, but you also very likely to need additional sensing such as tactile sensing we see in the previous keynote. So these sensing again, this may not exist in large scale, but after you acquire the general knowledge from the large scale data. And on top of that, if you add a small amount of these multi sensory signals, then I think the model is capable enough to infer the relationship between your new modalities and the previous visual modalities. So I think this is usually how we build this pyramid of from the data set and then we can see the robot skills will become more and more fine grained as we build into more fine grained data.

**[13:25–14:11] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, that's cool. We've mentioned model a lot already, so I do want to talk about it because they are the things that consume our train on the data. So in terms of modeling Jiachen, I want to start with you because I know Skild has a lot of great work on that side. We also just mentioned DINO and that it seems like one school of thought this summer is world action models like Dream Zero and that side, the other is companies that focus a bit more on in context, learning skilled and generalist. It seems like World Model also used videos to help robotics scale better, and I know in your work you guys also use video in a different way, so can you break it down for us a little bit? What is in context learning world action model versus that which one do you think which approach will scale better in the end？

**[14:12–14:15] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

You asked me for a heartache, so here's my first heartache.

**[14:14–14:15] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, let's do some hot takes. Yeah for sure.

**[14:16–14:21] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

I don't think World Action Model works. I'm pretty biased on this part. Okay, I'm a.

**[14:20–14:22] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, And also, could you share why as well? Yeah.

**[14:22–14:24] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Okay, yeah, yeah. Of course, I will share why.

**[14:23–14:24] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Of course, yeah for sure.

**[14:24–18:13] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

So let me start with VLA VLA is kind of model, you give it a prompt, usually a simple instruction, you just say grab the water and then you give some observation, then you try to predict the action, so this is just VLA and for in context learning you basically give a prompt, also really a text prompt, also really simple instructions, but then you give some more complex video, prompt it could be a human demo or could be a robot demo or could be what the robot have done in the past minute or two like a retrying data or whatever. So you give a demo and then you give the observation, you try to predict the action so the model try to instead of using the knowledge from the weight during the training through the training you actually try to predict the action mostly based on the context, what the information in the context, so this is why it's called in context learning. So then you get the World Action Model, World Action Model really. In the current frame like Dream Zero, all those models you get your prompt, you get your observation, then you try to generate some tokens, which is future videos or future images, and then condition On this generate visual tokens. You try to predict the action, so really one is just adding more test time compute when you do the inference time. Why I don't think one works, is this？ When like still start from VLA, what's wrong with VLA is like it doesn't generalize well, so if you ever train VLA, you find not only doesn't generalize to the new task, even for some old task already, you have some data in your data set, but you don't have enough quality quantity, they won't even do those tasks. And why it doesn't generalize well. There's multiple idea why it doesn't generalize well and one idea, I think at least we think it's a key issue is this particular question is underspecified. So if you think you say grab the water, there's like for each human you probably have ten to 20 different way to grab the water. It's really hard for a model to figure out which way in the data set they actually grab the water, so what the model, instead of doing, is just memorize the small details in the observation and try to overfit to it. That's why exactly why ICL solve this problem by giving a really dense instruction then this. This problem instead of becoming you give a much stronger prompt. When you give a stronger prompt, you end up solving this underspecified issue because you fully specified how the robot should act. However, for World Action Model, on the surface, it seems to solve the problem because you generate the video, what a future video is based on observation and the future video, you could generate the action perfectly, so that's that's fully specified, but again, you will have the issue from from a simple prompt to the future video. This is still under specified if you're familiar with all the world model, not the World Action Model, but the world model or Video gen image gen work, they actually have the exactly the same issue, so what they are doing is they doing some prompt expansion, so you get a simple prompt and you explain it to such detailed description of what happened in the image or video then you generate video so I don't think World Action Model solve this under specified issue. I don't think it's gonna scale, so what is gonna scale is you give it much detailed information so the model could learn, that's why I think why. Doesn't work.

**[18:13–18:22] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, that's that's really cool. Well I I actually had a question for how earlier but I I, I know Bayley, you're nodding like a lot and then do you have like, yeah, I. I was wondering if you have a follow up on this？

**[18:21–19:53] Bayley Wang｜PrismaX 联合创始人 & CEO**

I have a similar bitter hatred of a world action models, but for a different reason. If you've ever tried to actually like commercially do inference on a video generator or an image generator, it is quite expensive, right? If you? If you look at the Api costs, it's something like one cent per frame for images, 2030 cents for every 10s of video, and having to generate all of that in real time alongside the inference alongside running a robot quickly becomes cost prohibitive, I would argue. I think even in the Us, the cost of the compute for inferencing one of the like, whatever flux three action which generates four resolution videos alongside the actions just straight up the compute costs more than a human doing the same task right now, so there's a lot of practical issues besides the architectural issues, I would also argue that actions are a form of very, very compressed video that are being diffused out through the action expert, so making the action expert generate whole frames instead of action representations, it doesn't really solve any of your problems like maybe accuracy gets a little. Better, but fundamentally, you're still dealing with the sort of chaos that is a diffusion model where, as was said earlier, the prompt is merely a suggestion, and what actually comes out is up to the model's hopes and dreams. And clearly, we all would like better controllability in robotics models. That's one of the big problems right now. The prompt is something like pick up red object and move it to bin, and if there's two bins, it's unclear what happens next. Certainly it won't understand, left, and right, right? So I think all of these things are real usability issues, and being able to build systems that solve those is really important.

**[19:53–20:02] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah. Yeah, that's great and and Chris Max has a great block on robot safety is no, robots are safe and I recommend folks give that a read as well. Yeah, come to you, yeah.

**[20:02–20:05] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

I actually have a question for Jiachen Zhu. Sorry.

**[20:04–20:07] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

For sure, for sure, I know you're eager. Yeah, let's do it. Yeah.

**[20:06–20:13] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Yeah, yeah. Firstly, I definitely agree that you should have more detailed prompting the language, such as in context learning.

**[20:13–20:13] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Yeah.

**[20:13–20:43] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

I also didn't do World Action Model, so there's no conflict of interest, but I'm I'm really interested. So do you think the problem of World Action Model is that it does not have enough context or is the form of jointly predicting actions and the videos that makes it not scale? So if you say the key of scale is to have in context learning, but it seems the model itself can also be a World Action Model as long as we give it enough context.

**[20:43–21:43] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

I mean, yeah, it's not a mutual exclusive, so it's definitely you could do. You could do in context learning, and then you add some test time compute to make it generate, make it plan what going to happened after, but I feel in general it probably doesn't help because you just use more compute on to compute the same thing, it's more costly and you you still need to go back heavily, rely on the prompt. Yeah, I don't think, predict the action and image at the same time it's an issue. The issue really is the prompting because like I want to add one thing like because even now for people who do world model video, they didn't solve how we could do a better prompting to generate really reliable action, really reliable physics simulation. I don't think people who doing world action model could solve that either. Yeah, because it's quite non trivial, Yeah.

**[21:43–21:44] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Ok.

**[21:43–21:59] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Thank you, do you have more questions? I was like for future moderators, just outsource your questions to the panelists that will make our jobs easier, too. But I think it's a great question, though. Yeah, like the discussion of whether like role models, actually, what what are the benefits that it actually brings, right？

**[21:59–22:08] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Just sorry. I say World Action Model doesn't work. world model may work, but it's not a it's a completely different thing if you think about it.

**[22:08–22:37] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, I guess one last follow up on this is it seems like the benefit of that is having some sort of physical information encoded in the videos themselves, though, right? Because that help us take advantage of all the vast you know data that we have on the Internet because they can teach us a little bit about physical properties. So, yeah, what are your, what are your thoughts on that? I guess, for either how or J. Chen World action model also include those data? So it's helpful in terms of scaling the robotics better in the future.

**[22:39–23:08] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Well, I guess maybe we so I think we do need some form of prediction, So given a long sequence of other videos or other modalities, we need to have this ability to predict what will happen in the future given our actions. But I guess what, maybe, Jiachen said. The non practical thing here is the like you spend too much compute on generating the pixels, but maybe we want something other than that, maybe intermediate latent representations.

**[23:09–23:09] 中文旁白（视频开场导语）**

对啊。

**[23:09–23:09] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

对啊。

**[23:10–23:52] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

But which still encodes the physical properties that can help exactly. So getting to that point, I think I've personally always wondered something that videos don't always contain is the underlying physics, right? Because when we think about it when we open a heavier door versus a lighter weight door, or we pick up a you know a cup of water with water in it or without. From the video perspective, it might look very similar, but it's actually the actions behind it are different, so that's where the forces and tactile come in. How do I know you have a lot of work in that area? Can you share a little bit more? What are the bottlenecks that you work that you have worked through in the past couple of years? And yeah, what's what's something that you're most proud of recently？

**[23:52–26:06] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Yeah, I think talking about that, maybe in the context of human data collection. So nowadays, you probably see that people wearing a egocentric cameras on their hat, and then they doing data collection with their bare hands and that data can you can sell millions of data to different companies? And I think one of the major problem with that data is you do not have force informations, so there is a subtle difference of whether you want to use force informations in pre training and post training. But I do believe that at some stage of your training, you do need this kind of data. And the reason is that if you think about you want to doing some fine grained manipulations. And then usually what happens is that the objects you are interested in, for example, you want to assemble some furnitures or assemble some, some just a Cpu board. That's a that's one extreme example that many of the tiny screws are just within your hand. It cannot be observed from your egocentric cameras, so that's intrinsically not observable, and there are also like difference, as Junwu said. So when you so for many of the tasks, the amount of force you applied really matters. For example, if, if again, if you consider turning the screws, you need to apply the right amount of force when you're doing that instead of well, but that is not very clearly observed during your vision information. So I think one of my past projects is is is is a very cute idea that you just develop a glove with tactile sensors and then you collect this data using this, this tactile glove. And then the nice thing is that you can put the same glove onto a onto a robot hand because the robot and the human wear the same glove, the visual appearance is the same, they also use the same sensors and they can transfer better, but that's a kind of small scale research study in the post training stage. But in the future, if we see that we have very great technical sensors, very affordable and robust sensors, it's also possible to imagine we can collect millions of hours data of that and to incorporate into our pre training data set. Yeah, I think that's a very that's one of the very promising direction I currently focus on.

**[26:07–26:23] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

That's cool. Yeah, tactile data in pre training that is definitely a future direction. Bayley, maybe you're one of the companies that has sold millions dollars worth of data to other of your clients. What are your thoughts on dexterous manipulation and the role that tactile data play in it？

**[26:24–28:54] Bayley Wang｜PrismaX 联合创始人 & CEO**

On the sort of commercial side of things we see a lot of interest in tactile data from researchers and like smaller projects by and large, the larger projects are still they're still sort of lagging behind the frontier of research, I would say, and more focused on taking what is tried and tested and true and trying to roll it out. You sort of see a bifurcation this year where the guys that have already spent a bunch of money on Physical AI are trying to take that, take those investments and put them in the real world And to do that, you really want to take something that you know how to control, you understand well and roll it out in a reliable product, certainly from university research labs, more frontier research efforts at these larger companies, we see more interest in tactile data, and I think one of the biggest issues we see with tactile like sort of standardizing tactile data and getting it out in the wild isn't necessarily the cost of the sensors or reliability. It's really there's too many choices right now. So you risk vendor lock in into a vendor which like quite frankly, none of the vendors of like dexterous hands or tactile sensors could be called large established companies right now. Maybe they're big. Startups, maybe they're maybe they're like really big pre Ipo, but the fact remains the supply chain is fickle. And if the like investment wins change, or the strategy changes, you could see the sensor you built your model on go out of business, and it's it's it's really difficult to to swap that like your cross tactile sensor transfer is not something that anyone's thought about. So as a result, and plus, there's in the Us, there's a lot of like supply chain risks due to upcoming regulations. I think a lot of people are aware that there will be significant regulations on where you can source your robotic parts from later this year. I think because of all this, there is a bit of hesitation in, actually. Adopting these things at scale, the nice thing about 1-DoF sensorless gripper is that it's a highly fungible device and you can easily swap it with one from a third party vendor and it'll probably be fine. You can't really do that with tactile hands. They're all slightly different, but I do think it's a really interesting topic, and I think 2027, we're going to see a lot more from the commercial frontier labs doing tactile. I think the first milestone is to show that tactile sensors improve model performance measurably for a task which isn't like obviously requires tactile sensors like no, you cannot tell me that the success rate of picking roses off of Bush was 0% before you added the force sensors and rose to like 30% because obviously you need that, but taking like an ordinary ordinary task like manipulating fasteners or opening jars and showing that the tactile sensors make the performance better. I think we'll go a long ways into driving adoption for these things.

**[28:55–29:20] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, that's an interesting take jiachen for the S1 demos. It seems like it doesn't really specifically mention tactile modality, but the videos did show the robot holding pans and woks and do even tasks like flipping pancakes, so does some of the in context learning work? Does that help us like do we have less need to record these tactile data, or what are your thoughts with the work on in context learning？

**[29:20–30:19] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

No, I think almost everyone like who work at Robotics want to incorporate tactile, because it's obviously like that's one of the most information dense, and I don't think it's a contradictory in context learning. Sometimes you may not have to use tactile, but use it, give it much better performance and much easier to learn. I feel although everyone want to use it is still the the issues. There are not enough data to to use it, and it seems like all the. Technology about textiles is not converging, so yeah, there's a like people are really hesitating to really deciding what kind of tactile sensors they want to use because they afraid later that might change and all the data you collect may not be useful. So I feel people definitely want to use it, but it's still not sure what's the best way to start. Yeah.

**[30:20–31:03] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, that's very interesting. Well, we've talked about data and model and dexterous manipulation and tactile. So after these three big sections, I was wondering to if we can tie all these together into like scaling discussions. So maybe the following three questions are more open ended, and and maybe in a more rapid fire fashion, but I think the first big topic, or the buzzword of the summer, I think it's agentic robotics people all talk about it's a big paradigm shift, right? Maybe we finally can get away from these end to end black box that we really don't have no control over. We don't know how safe they are. Yeah, just I was wondering maybe one by one, What are your thoughts on agentic robotics? And yeah, what are your thoughts？

**[31:03–33:12] Bayley Wang｜PrismaX 联合创始人 & CEO**

Have you ever seen Claude try to drive a robot, it's really bad in practice this is one of those situations where like academic success rate, the number of times you like drop the ball in the box or whatever is very high because after a lot of retries you eventually figure it out, but in practice if you watch it happen, it takes like several minutes and several cents for it to run run enough inference to complete the task. Currently, the cost of using GPT-6 Astra to operate a robot is significantly more than like hiring a Phd to complete your manufacturing task because you know GPT-6 Astra probably has 15 trillion parameters and runs on a server that consumes a measurable fraction of a megawatt. I will say though the idea of generating the actions in the same output space as the prompt input space is really interesting. I would say one of the big advantages of language models is that because the conditioning and the outputs are in the same space they can, you can self reflect, control them, they can look at their past outputs and use that to condition the future outputs and you can train them to do this right through. Reinforcement, learning, the diffusion based systems that generate latent actions are much worse in this aspect. The actions live in a completely different space at best. You can like put them back as text into the language backbone, but it's unclear that that produces good performance, and I think in 2026, we're all used to being being able to see like my agent didn't complete the job better. Well, let me go complain to it and have it do a better job. You cannot do that for current robotics models, you just keep on re prompting until the answer is right. If you've ever used an image generator, right, it's the same game. When you go use like the GPT Interactive Image generator, it's not that the diffusion head is thinking, it's that the language model thinks about what to send, what new prompt to send the diffusion to the diffusion head. And maybe that's how robotics will pan out, that you're going to have some sort of large agent do the subprompting in order to generate the physical actions. And the actual action generator is a lot more limited. And maybe that'll give us the observability we want. Quite frankly, like all of the interesting long horizon demos you see today, have some sort of LLM running in the background to sort of plan these things out. It's not that the action generator and generates like 10min of actions.

**[33:12–33:22] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, that's an interesting point. By the way, I think I know why we still have Jerry working on the piano robot rather than a GPT-6 model. Maybe it's a good point on the cost difference.

**[33:22–33:23] Bayley Wang｜PrismaX 联合创始人 & CEO**

Ten ten cents per key.

**[33:23–33:27] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, maybe yeah. I mean, I'm moving on to how to. Yeah, thoughts on that.

**[33:27–34:54] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

Yeah, I I agree that the agentic robotics current paradigm is very, very slow, so you pick up something, it may take 2min, and it's very expensive, expensive in terms of that, you need to make multiple Api calls. But I do think it's very amazing in terms of some other capabilities. If you think about so many of the many of the colleagues building robotics foundation models so they are they are focuses on, for example, the memory capabilities and also the reasoning capabilities. And they seems to be very already built in when you use the agent to plan for your robot. So I think that is one of the one of the major achievements that I think or the major advantage of using agentics. And I think maybe currently the the major bottleneck of using agents plus robots is sometimes I mean most of the times your low level control is still not good enough for more complicated robots in the sense that even if your agent can tell you okay, if you, if you pick up this thing doing certain kind of motions, then you can finish the task, but the robot is not able to do that, it's not able to follow that instruction. I think there are lots of tremendous works to be done in that area, but I do think on the higher level memorizations or reasoning part, this is really doing an amazing job that I didn't expect it. Maybe one year ago.

**[34:55–34:56] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

That's cool, Jiachen.

**[34:57–36:14] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Yeah, I I think this agentic robotics thing is really I. I feel it's a wake up call for a lot of people who doing robotics is, I say, probably 99% of the startups, the research lab, we realize they must incorporate LLM into their current models. There's no other choice because like because those LLM have such good vision capability that we cannot imagine, like for all the original models, because in the like, like even for the if you think about those all the robot models, even you have the best, like infinite capital, you can purchase all the egocentric video of the world you probably only cover like 20% or 30% scenario in the world, so you must use internet data to help you to cover the rest 70 or 80% since those LLMs already trained on Internet scale of data. There's no reason for the robots to actually to like retrain the robot model on those Internet you can just use the capability already have have in the LLMs. Yeah, I think it's a wake up call again. It's like everyone realized we have to use LLM in our models, Yeah.

**[36:13–36:25] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Yeah, makes sense, make things more more efficient. But does that mean like the pure robot learning companies will go go out of business Or like, do people still want to do end to end learning or do they want to shift more to the agentic side？

**[36:25–37:25] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

I would say people will incorporate LLMs, but it's really hard to know what's the right way to do it. So there's still a lot of research going on what, whether you have a bad level or you have a like you, you just make the upper model more efficient or you build the harness around it like there's not sure how to do it. Also, for like for robotic, the value capture is like really complex, so I don't think those LLM model will have too much interest to really hire a thousand people who. Do a forward deployment in the factory or whatever. So like I feel like a lot of know how for model like the technology for models, I think for most of the startup now they have the equal starting point, more like because the LLMs but other know how for deployment, for how to use your data better. What's the kind of data works so they those are like still the core strengths of the robot startups or robot company.

**[37:25–38:02] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

For sure, one more quick question on on scaling side, I know a lot of folks are interested about cross embodiment and cross robot transfers in an upcoming interview. Hopefully some of you will see soon there's another opinion that it's actually we can't scale to other, for if we only have one single brain because nature, because of evolution, we only control our body. And for animals, their brains only control their bodies. But it seems like companies like Skild and some other companies are doing one brain on multiple bodies and to help things scale better. What are your thoughts on that? We can start with Josh and come back this way.

**[38:01–38:27] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Okay, yeah, I mean, I'm obvious biased. I definitely believe this one. Brain story like I have this human brain, I can operate the humanoid, I can operate by menu, I can operate a robot dog, I can even operate a drone. I can operate all kinds of robots without, like we're using the same brain, so if I can do it, I don't think like the artificial brain cannot do it.

**[38:21–38:22] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

不啊。

**[38:27–38:28] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

I see so.

**[38:27–38:32] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

So there's I like there's absolutely no reason why.

**[38:32–38:38] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

I see, I see you're saying we're using some other tools to control these other bodies, but we're still using our brain eventually.

**[38:32–38:54] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Like yeah, so. Yeah. Yeah, I mean your brain is so good you just give it the interface. Like let's say I build the best artificial brain then for whatever robot I want. I just give them. Gave him the interface and it was just able to do it just like how the human brain could control all kind of robots.

**[38:54–38:54] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

Cool. Thank you.

**[38:54–38:54] Jiachen Zhu｜Skild AI 研究科学家（背景板同时标注 Humix AI 创始人 & CEO）**

Yeah.

**[38:55–40:09] Haozhi Qi｜Amazon Frontier AI & Robotics (FAR) 研究员**

In your last sentence, you talk about the interface. I agree that we should have some good interface so that we can do cross embodiment learning. So for example, we just control our body, but when we play video games, we can control different animation characters to do things, but one important thing is that when we control that we always control in an abstract level, so we go forward backward, and then doing attack stop. So it's kind of not controlling each of the joints, each of the robot joints, but also on some abstracted concept. So if in the future or maybe in the coming years, we have some shared interface between different robots, humanoid mobile robots or as you said, maybe drones, then in this case, I definitely believe if you have a model capable enough, we can have the same perception, reasoning, and then finally. Coming up some control laws to control over these interfaces? Yeah, I think that's a that's very promising. What remains uncertain is about whether how low level you want the control interface be. Maybe you do not want to control each actuators just using one model.

**[40:10–41:47] Bayley Wang｜PrismaX 联合创始人 & CEO**

So I think that the vision prior that the VLA or VLM or whatever learns is a very powerful vision prior and is basically embodiment agnostic, right? If you think about understanding the world, no matter what tool you're using to interact with it, you know a bottle's a bottle, a bottle cap is a bottle cap, and you like vaguely know what actions you need to generate, then the actual embodiment. Specific mid training, fine tuning or whatever is really an engineering choice. Certainly, if you fit down to one or two embodiments, you can get better performance with a smaller model, and maybe that's what you want. But maybe if you're a like a posted inference provider, you would like a universal backbone that operates multiple robots because that doesn't mean that means you don't need to balance the number of deployments you need per model checkpoint, but I think the real answer is we need fewer different types of embodiment. We saw this problem last year where there was an unreasonable explosion of 6-DoF quasi-direct-drive arms, and it was very challenging to make a decision on what embodiment to focus on this year, thanks to like Yam and a couple of other embodiments, the answer is much clearer, and that's making scaling as a. Sort of industry and as a community as a whole, much easier because it means we can share checkpoints, share data across different projects. I think for the newer shapes, like dexterous hands or wheeled humanoids, we're going to see a similar collapse as some of the smaller vendors either merge into the larger ones or disappear, leaving a few well established, reasonably priced embodiments, and I think that will make things a lot easier for just for reference. Last year, I think there were over 250 hardware vendors across the bimanual manipulator and QDD arm space, and it is really hard to scale operations to cover all of these. This year, it's much easier.

**[41:47–42:15] Junwu Zhang｜主持人 · Blue River Technology 高级机器人软件工程师**

I see well, we are out of time. For my last question, I was gonna ask, do we already have consensus on scaling the scaling moment arriving in robotics, but just from all these different takes today, I think we're well on our way. We have still a lot of great insights and discussions, and yeah, today, we look at this from data perspective, model and dexterity, and we also tie back to scaling at the end. I hope you guys enjoyed the insights and let's give it up for our panelists again. Thank you.
