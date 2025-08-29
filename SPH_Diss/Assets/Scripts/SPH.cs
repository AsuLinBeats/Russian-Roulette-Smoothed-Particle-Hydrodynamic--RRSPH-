using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using System.Runtime.InteropServices;



[System.Serializable]
[StructLayout(LayoutKind.Sequential, Size = 44)] // ȷ�����ӿ��Ա����͵���ɫ�� 
//[StructLayout(LayoutKind.Sequential, Pack = 1)]
public struct Particle
{
    public float pressure;
    public float density;
    public Vector3 currentForce;
    public Vector3 velocity;
    public Vector3 position;
}
public class SPH : MonoBehaviour
{

    [Header("General")]
    public Transform collisionSphere; // allows interact with external item
    public bool showParticle = true;
    // �������񴴽�
    // ÿ����ָ������������
    public Vector3Int numberToSpawn = new Vector3Int(10, 10, 10);

    public Vector3 boxSize = new Vector3(4, 10, 3);// �߽�
    public Vector3 spawnCentre;
    public float particleRadius = 0.1f;
    public float spawnJitter = 0.2f; // �������������, ������ھ��ȵ����

    private int totalParticles
    {
        get
        {
            return numberToSpawn.x * numberToSpawn.y * numberToSpawn.z;
        }
    }

    [Header("Particle Rendering")]
    public Mesh particleMesh;
    public float particleRenderSize = 8f;
    public Material particleMaterial;

    [Header("Compute")] // �����������������������ɫ��
    public ComputeShader shader;
    public Particle[] particles;

    private ComputeBuffer _argsBuffer; // temp buffer
    public ComputeBuffer _particlesBuffer; // ����ģ���е���������

    [Header("Fluid Constrains")]
    // ����shader�ж���ĵ���SPH.csû�еı���
    public float boundDamping = -0.15f;
    public float viscosity = -0.07f;
    public float particleMass = 2f;
    public float gasConstant = 2f;
    public float restDensity = 1f;
    public float timestep = 0.0035f;

    [Header("Russian Roulette")]
    public float rouletteProbability = 0.9f;
    //public bool enableRussianRoulette = true;
    //public int minNeighbour = 5;
    // public bool useAdaptiveRR = true;
    //public int maxNeighbour = 20;
    //public float samplingPower;
    //public bool enableNeighborSampling = true;
    //public float neighborInclusionProbability = 0.8f;

    public bool ApplyRussianRouletteInDensity;
    public bool ApplyRussianRouletteInForce;

    // optimisation parameter
    private ComputeBuffer _particleIndices;
    private ComputeBuffer _particleCellIndices;
    private ComputeBuffer _cellOffsets;
    // kernels
    private int integrateKernel;
    private int computeForceKernel;
    private int densityPressureKernel;
    private int hashParticlesKernel;
    private int sortKernel;
    private int calculateCellOffsetsKernel;

    // init particles
    public void Awake()
    {
        // init
        SpawnParticlesIndex(); // ����particle

        uint[] args =
        {
            particleMesh.GetIndexCount(0),
            (uint) totalParticles,
            particleMesh.GetIndexStart(0),
            particleMesh.GetBaseVertex(0),
            0
        };
        // Create buffer
        _argsBuffer = new ComputeBuffer(1, args.Length * sizeof(uint), ComputeBufferType.IndirectArguments);
        _argsBuffer.SetData(args);
        // ����particle buffer
        _particlesBuffer = new ComputeBuffer(totalParticles, 44);
        _particlesBuffer.SetData(particles);
        // space optimisation buffer
        _particleIndices = new ComputeBuffer(totalParticles, 4);
        _particleCellIndices = new ComputeBuffer(totalParticles, 4);
        _cellOffsets = new ComputeBuffer(totalParticles, 4);
        // init particle indices and send to buffer (allocate unique index for each particle)
        uint[] particleIndices = new uint[totalParticles];

        for (int i = 0; i < particleIndices.Length; i++)
        {
            particleIndices[i] = (uint)i;
        }
        _particleIndices.SetData(particleIndices);

        SetupComputeBuffers();
    }

    // spawn particle
    private void SpawnParticlesIndex()
    {

        // ����particle�����뵽computerbuffer��
        Vector3 spawnPoint = spawnCentre;
        List<Particle> _particles = new List<Particle>(); // temp particle list

        for (int x = 0; x < numberToSpawn.x; x++)
        {
            for (int y = 0; y < numberToSpawn.y; y++)
            {
                for (int z = 0; z < numberToSpawn.z; z++)
                {
                    // create new particle based on calculation result
                    Vector3 spawnPos = spawnPoint + new Vector3(x * particleRadius * 2, y * particleRadius * 2, z * particleRadius * 2);
                    // avoid perfect sort
                    spawnPos += Random.onUnitSphere * particleRadius * spawnJitter;
                    Particle p = new Particle
                    {
                        position = spawnPos
                    };
                    _particles.Add(p);
                }
            }
        }
        // save ALL particles generated to particles array
        particles = _particles.ToArray();
    }

    // ���ӻ�����
    // allow to define simple drawings
    private void OnDrawGizmos()
    {
        Gizmos.color = Color.red;
        Gizmos.DrawWireCube(Vector3.zero, boxSize); // boundary visualisation

        if (Application.isPlaying)
        {
            Gizmos.color = Color.cyan;
            Gizmos.DrawWireSphere(spawnCentre, 0.1f); // generate centre
        }
    }
    // ��ȾGPU���ӵ�������
    // �������ӵ�����������ɫ���ж���ı���
    // cache ID to avoid searching cost
    private static readonly int SizeProperty = Shader.PropertyToID("_size");
    private static readonly int ParticlesBufferProperty = Shader.PropertyToID("_particlesBuffer");

    private void Update()
    {
        // uPDATE so shader lmpws state of fluid node
        particleMaterial.SetFloat(SizeProperty, particleRenderSize);
        particleMaterial.SetBuffer(ParticlesBufferProperty, _particlesBuffer);
        // ����ͬ��buffer���������Щ��������ɫ���е�λ��
        // ���ݲ���Ҫ��gpu�ص�CPU

        if (showParticle)
        // ��Ⱦʵ������
        {
            // start rendering
            Graphics.DrawMeshInstancedIndirect(
                particleMesh,
                0,
                particleMaterial,
                new Bounds(Vector3.zero, boxSize),
                _argsBuffer,
                castShadows: UnityEngine.Rendering.ShadowCastingMode.Off
            );
        }
    }

    private void SetupComputeBuffers()
    {
        // get id of GPU kernel
        integrateKernel = shader.FindKernel("Integrate");
        computeForceKernel = shader.FindKernel("ComputeForces");
        densityPressureKernel = shader.FindKernel("ComputeDensityPressure");
        hashParticlesKernel = shader.FindKernel("HashParticles");
        sortKernel = shader.FindKernel("BitonicSort");
        calculateCellOffsetsKernel = shader.FindKernel("CalculateCellOffsets");
        // set paramet=er
        shader.SetInt("particleLength", totalParticles);
        shader.SetFloat("particleMass", particleMass);
        shader.SetFloat("viscosity", viscosity);
        shader.SetFloat("gasConstant", gasConstant);
        shader.SetFloat("restDensity", restDensity);
        shader.SetFloat("boundDamping", boundDamping);
        shader.SetFloat("pi", Mathf.PI);
        shader.SetVector("boxSize", boxSize);

        shader.SetFloat("radius", particleRadius);
        shader.SetFloat("radius2", particleRadius * particleRadius);
        shader.SetFloat("radius3", particleRadius * particleRadius * particleRadius);
        shader.SetFloat("radius4", particleRadius * particleRadius * particleRadius * particleRadius);
        shader.SetFloat("radius5", particleRadius * particleRadius * particleRadius * particleRadius * particleRadius);
        shader.SetFloat("radius6", particleRadius * particleRadius * particleRadius * particleRadius * particleRadius * particleRadius);

        // Russian roulette related
        shader.SetFloat("rouletteProbability", rouletteProbability);
        //shader.SetInt("enableRussianRoulette", enableRussianRoulette ? 1 : 0);
      //  shader.SetInt("minNeighbour", minNeighbour);
        // shader.SetInt("useAdaptiveRR", useAdaptiveRR ? 1 : 0);
        //shader.SetInt("maxNeighbour", maxNeighbour);
        //shader.SetFloat("samplingPower", samplingPower);
       // shader.SetBool("enableNeighborSampling", enableNeighborSampling);
      //  shader.SetFloat("neighborInclusionProbability", neighborInclusionProbability);
        shader.SetFloat("_Time", Time.time);


        shader.SetBool("applyRRinDensity", ApplyRussianRouletteInDensity);
        shader.SetBool("applyRRinForce", ApplyRussianRouletteInForce);

        // bind buffer to each kernel
        shader.SetBuffer(integrateKernel, "_particles", _particlesBuffer);
        shader.SetBuffer(computeForceKernel, "_particles", _particlesBuffer);
        shader.SetBuffer(densityPressureKernel, "_particles", _particlesBuffer);
        shader.SetBuffer(hashParticlesKernel, "_particles", _particlesBuffer);


        shader.SetBuffer(computeForceKernel, "_particleIndices", _particleIndices);
        shader.SetBuffer(densityPressureKernel, "_particleIndices", _particleIndices);
        shader.SetBuffer(hashParticlesKernel, "_particleIndices", _particleIndices);
        shader.SetBuffer(sortKernel, "_particleIndices", _particleIndices);
        shader.SetBuffer(calculateCellOffsetsKernel, "_particleIndices", _particleIndices);


        shader.SetBuffer(computeForceKernel, "_particleCellIndices", _particleCellIndices);
        shader.SetBuffer(densityPressureKernel, "_particleCellIndices", _particleCellIndices);
        shader.SetBuffer(hashParticlesKernel, "_particleCellIndices", _particleCellIndices);
        shader.SetBuffer(sortKernel, "_particleCellIndices", _particleCellIndices);
        shader.SetBuffer(calculateCellOffsetsKernel, "_particleCellIndices", _particleCellIndices);

        //  shader.SetBuffer(integrateKernel, "_particles", _particlesBuffer);
        shader.SetBuffer(computeForceKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(hashParticlesKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(densityPressureKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(calculateCellOffsetsKernel, "_cellOffsets", _cellOffsets);
    }

    private void SortParticles()
    {
        // GPU sorting
        for (var dim = 2; dim <= totalParticles; dim <<= 1)
        {
            shader.SetInt("dim", dim);
            for (var block = dim >> 1; block > 0; block >>= 1)
            {
                shader.SetInt("block", block);
                shader.Dispatch(sortKernel, totalParticles / 256, 1, 1);
            }
        }
    }

    private void FixedUpdate()
    {
        // update dynamic param
        shader.SetVector("boxSize", boxSize);
        shader.SetFloat("timestep", timestep);
        shader.SetVector("spherePos", collisionSphere.transform.position);
        shader.SetFloat("sphereRadius", collisionSphere.transform.localScale.x / 2);
        shader.SetFloat("_Time", Time.time);
        // int groupCount = Mathf.CeilToInt((float)totalParticles / 100.0f);
        // ��100����Ϊ�����ڼ�����ɫ����ʹ����100���߳�, ��ʱ����ȷ��particle�������Ա�100����
        // int groups = Mathf.CeilToInt(totalParticles / 100);
        // SPH calculation
        shader.Dispatch(hashParticlesKernel, totalParticles / 256, 1, 1); // Now each particles has a cell number attached 

        SortParticles();

        shader.Dispatch(calculateCellOffsetsKernel, totalParticles / 256, 1, 1);
        shader.Dispatch(densityPressureKernel, totalParticles / 256, 1, 1);
        shader.Dispatch(computeForceKernel, totalParticles / 256, 1, 1);
        shader.Dispatch(integrateKernel, totalParticles / 256, 1, 1);
        // shader.Dispatch(integrateKernel, totalParticles / 100, 1, 1);
    }
}
