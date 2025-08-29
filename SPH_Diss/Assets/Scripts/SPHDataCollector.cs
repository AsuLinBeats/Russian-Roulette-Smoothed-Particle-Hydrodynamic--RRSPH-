using System.IO;
using System.Text;
using System.Globalization;
using System.Runtime.InteropServices;
using UnityEngine;

[DefaultExecutionOrder(1000)] // 在 SPHINIT 之后执行，避免第一次取 buffer 为空
public class SPHDataCollector : MonoBehaviour
{
    // ========= 与 GPU/HLSL 的 Particle 结构严格对齐 =========
    // HLSL:
    // struct Particle {
    //   float pressure;
    //   float density;
    //   float3 currentForce;
    //   float3 velocity;
    //   float3 position;
    // };
    [StructLayout(LayoutKind.Sequential)]
    public struct Particle
    {
        public float pressure;     // 4
        public float density;      // 4
        public Vector3 currentForce; // 12
        public Vector3 velocity;     // 12
        public Vector3 position;     // 12
        // 总计 44 字节；StructuredBuffer 按元素拷贝即可
    }

    // 采样模式
    public enum SaveMode { FrameBased, TimeBased }
    [Header("Sampling")]
    public SaveMode saveMode = SaveMode.TimeBased;
    public int saveIntervalFrames = 60;   // 帧间隔
    public float saveIntervalTime = 1f; // 秒间隔
    public bool writeOneFilePerSample = true; // 每次采样单独文件；否则追加到同一文件
    public string folderName = "SPH_CollectedData";
    public string filePrefix = "sph_data";

    // 运行时绑定
    private SPHIMPORTANCE sph;                 // 你的主控脚本
    private ComputeBuffer particleBuffer;      // GPU 粒子缓冲
    private int particleCount;                 // 粒子数
    private string folderPath;
    private int fileIndex = 0;
    private float timeSinceLastSave = 0f;
    private string aggregatedFilePath;         // 追加模式时的文件路径（单一大文件）

    void Awake()
    {

    }

    void Start()
    {
        sph = GetComponent<SPHIMPORTANCE>();
        if (sph == null)
        {
            Debug.LogError("[SPHDataCollector] Cannot find SPHIMPORTANCE on the same GameObject.");
        }
        // 目录
        folderPath = Path.Combine(Application.dataPath, folderName);
        if (!Directory.Exists(folderPath))
            Directory.CreateDirectory(folderPath);

        // 绑定 GPU buffer
        TryBindBuffers();

        // 为避免覆盖，找到空档编号
        if (writeOneFilePerSample)
        {
            while (File.Exists(Path.Combine(folderPath, $"{filePrefix}_{fileIndex:D4}.csv")))
                fileIndex++;
        }
        else
        {
            // 生成聚合文件路径（时间戳保证不覆盖）
            var ts = System.DateTime.Now.ToString("yyyyMMdd_HHmmss");
            aggregatedFilePath = Path.Combine(folderPath, $"{filePrefix}_ALL_{ts}.csv");
            // 写表头
            if (!File.Exists(aggregatedFilePath))
            {
                using (var w = new StreamWriter(aggregatedFilePath, false, Encoding.UTF8))
                {
                    // 文件级元信息
                    WriteHeaderMeta(w);
                    // 表头
                    w.WriteLine("fileIndex,frame,time,particleCount,id,px,py,pz,vx,vy,vz,density,pressure,fx,fy,fz");
                }
            }
        }
    }

    void Update()
    {
        // 动态确保 buffer 已创建（首次几帧或切换场景时）
        if (particleBuffer == null) TryBindBuffers();
        if (particleBuffer == null) return;

        switch (saveMode)
        {
            case SaveMode.FrameBased:
                if (Time.frameCount % Mathf.Max(1, saveIntervalFrames) == 0) SaveSample();
                break;
            case SaveMode.TimeBased:
                timeSinceLastSave += Time.deltaTime;
                if (timeSinceLastSave >= Mathf.Max(1e-6f, saveIntervalTime))
                {
                    SaveSample();
                    timeSinceLastSave = 0f;
                }
                break;
        }

        // 手动快捷键（可选）：F5 立即保存
        if (Input.GetKeyDown(KeyCode.F5)) SaveSample();
    }

    // 尝试从你的 SPHIMPORTANCE 脚本绑定 ComputeBuffer 和粒子数
    void TryBindBuffers()
    {
        if (sph == null) return;

        // 你的脚本里 _particlesBuffer 是 public，这里直接取
        particleBuffer = sph._particlesBuffer;

        if (particleBuffer != null)
        {
            // ComputeBuffer.count 就是元素个数
            particleCount = particleBuffer.count;
        }
    }

    void SaveSample()
    {
        if (particleBuffer == null || particleCount <= 0)
        {
            Debug.LogWarning("[SPHDataCollector] Particle buffer not ready.");
            return;
        }

        // 从 GPU 读回
        var data = new Particle[particleCount];
        particleBuffer.GetData(data);

        if (writeOneFilePerSample)
        {
            // 独立文件（带编号 + 时间戳，避免覆盖）
            string ts = System.DateTime.Now.ToString("yyyyMMdd_HHmmss_fff");
            string filePath = Path.Combine(folderPath, $"{filePrefix}_{fileIndex:D4}_{ts}.csv");
            using (var w = new StreamWriter(filePath, false, Encoding.UTF8))
            {
                // 文件头（含当前模拟参数快照）
                WriteHeaderMeta(w);
                // 表头
                w.WriteLine("id,px,py,pz,vx,vy,vz,density,pressure,fx,fy,fz");

                // 数据
                var ci = CultureInfo.InvariantCulture;
                for (int i = 0; i < particleCount; i++)
                {
                    var p = data[i];
                    w.WriteLine(string.Format(ci,
                        "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11}",
                        i,
                        p.position.x, p.position.y, p.position.z,
                        p.velocity.x, p.velocity.y, p.velocity.z,
                        p.density, p.pressure,
                        p.currentForce.x, p.currentForce.y, p.currentForce.z));
                }
            }
            Debug.Log($"[SPHDataCollector] Saved {particleCount} particles -> {filePath}");
            fileIndex++;
        }
        else
        {
            // 追加到一个大文件，行内带 fileIndex/frame/time
            using (var w = new StreamWriter(aggregatedFilePath, true, Encoding.UTF8))
            {
                var ci = CultureInfo.InvariantCulture;
                for (int i = 0; i < particleCount; i++)
                {
                    var p = data[i];
                    w.WriteLine(string.Format(ci,
                        "{0},{1},{2:F6},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12},{13},{14}",
                        fileIndex, Time.frameCount, Time.time, particleCount, i,
                        p.position.x, p.position.y, p.position.z,
                        p.velocity.x, p.velocity.y, p.velocity.z,
                        p.density, p.pressure,
                        p.currentForce.x, p.currentForce.y, p.currentForce.z));
                }
            }
            Debug.Log($"[SPHDataCollector] Appended {particleCount} particles -> {aggregatedFilePath} (sample #{fileIndex})");
            fileIndex++;
        }
    }

    // 写入一次性的头部信息，记录当前关键模拟超参数，便于复现
    void WriteHeaderMeta(StreamWriter w)
    {
        if (sph == null)
        {
            w.WriteLine($"# Frame={Time.frameCount}, Time={Time.time:F6}s, ParticleCount={(particleBuffer != null ? particleBuffer.count : 0)}");
            return;
        }

        // 从 SPHIMPORTANCE 里抓关键参数（都在你的脚本中是 public）
        w.WriteLine($"# Frame={Time.frameCount}, Time={Time.time:F6}s");
        w.WriteLine($"# ParticleCount={(particleBuffer != null ? particleBuffer.count : 0)}");

        // Box & sphere
        w.WriteLine($"# boxSize={sph.boxSize.x},{sph.boxSize.y},{sph.boxSize.z}");
        if (sph.collisionSphere != null)
            w.WriteLine($"# spherePos={sph.collisionSphere.position.x},{sph.collisionSphere.position.y},{sph.collisionSphere.position.z}, sphereRadius={sph.collisionSphere.localScale.x / 2f}");

        // Physical params
        w.WriteLine($"# particleMass={sph.particleMass}, viscosity={sph.viscosity}, gasConstant={sph.gasConstant}, restDensity={sph.restDensity}, timestep={sph.timestep}");
        w.WriteLine($"# radius={sph.particleRadius}");

        // RR & Reservoir flags
       // w.WriteLine($"# applyRRinDensity={sph.ApplyRussianRouletteInDensity}, applyRRinForce={sph.ApplyRussianRouletteInForce}, rouletteProbability={sph.rouletteProbability}, minNeighbour={sph.minNeighbour}");
        w.WriteLine($"# enableReservoir={sph.enableReservoir}, reservoirSize={sph.reservoirSize}, samplingPower={sph.samplingPower}");

        // Scenario（如果你的 SPHIMPORTANCE 有这个字段）
        var scenarioField = typeof(SPHIMPORTANCE).GetField("scenario");
        if (scenarioField != null)
        {
            var sc = scenarioField.GetValue(sph);
            w.WriteLine($"# scenario={sc}");
        }

        // 列说明
        if (writeOneFilePerSample)
            w.WriteLine("# columns: id,px,py,pz,vx,vy,vz,density,pressure,fx,fy,fz");
        else
            w.WriteLine("# columns: fileIndex,frame,time,particleCount,id,px,py,pz,vx,vy,vz,density,pressure,fx,fy,fz");
    }
}
