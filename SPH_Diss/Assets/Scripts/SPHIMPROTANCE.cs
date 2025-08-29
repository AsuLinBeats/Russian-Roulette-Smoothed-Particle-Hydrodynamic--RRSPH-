using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using UnityEngine;

public class SPHIMPORTANCE : MonoBehaviour
{
    [Header("General")]
    public Transform collisionSphere;
    public bool showParticle = true;
    public Vector3Int numberToSpawn = new Vector3Int(10, 10, 10);
    public Vector3 boxSize = new Vector3(4, 10, 3);
    public Vector3 spawnCentre;
    public float particleRadius = 0.1f;
    public float spawnJitter = 0.2f;

    private int totalParticles => particles != null ? particles.Length : 0;

    [Header("Particle Rendering")]
    public Mesh particleMesh;
    public float particleRenderSize = 8f;
    public Material particleMaterial;

    [Header("Compute")]
    public ComputeShader shader;
    public Particle[] particles;

    private ComputeBuffer _argsBuffer;
    public ComputeBuffer _particlesBuffer;
    private ComputeBuffer _particleIndices;
    private ComputeBuffer _particleCellIndices;
    private ComputeBuffer _cellOffsets;

    [Header("Fluid Constrains")]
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
    //public int maxNeighbour = 20;
    //public bool enableNeighborSampling = true;
    //public float neighborInclusionProbability = 0.8f;
    //public float alpha;

    public bool ApplyRussianRouletteInDensity;
    public bool ApplyRussianRouletteInForce;
    public float samplingPower;

    [Header("Reservoir")]
    public bool enableReservoir;
    public int reservoirSize;

    [Header("Scenario")]
    public SPHScenario scenario = SPHScenario.DamBreak;

    public enum SPHScenario
    {
        DamBreak,
        WaterDrop,
        LargePool,
        DamBreakWithObstacle,
        TaylorGreenVortex
    }

    // kernels
    private int integrateKernel;
    private int computeForceKernel;
    private int densityPressureKernel;
    private int hashParticlesKernel;
    private int sortKernel;
    private int calculateCellOffsetsKernel;

    public void Start()
    {
        SpawnParticlesIndex();

        uint[] args =
        {
            particleMesh.GetIndexCount(0),
            (uint)totalParticles,
            particleMesh.GetIndexStart(0),
            particleMesh.GetBaseVertex(0),
            0
        };
        _argsBuffer = new ComputeBuffer(1, args.Length * sizeof(uint), ComputeBufferType.IndirectArguments);
        _argsBuffer.SetData(args);

        _particlesBuffer = new ComputeBuffer(totalParticles, Marshal.SizeOf(typeof(Particle)));
        _particlesBuffer.SetData(particles);

        _particleIndices = new ComputeBuffer(totalParticles, sizeof(uint));
        _particleCellIndices = new ComputeBuffer(totalParticles, sizeof(uint));
        _cellOffsets = new ComputeBuffer(totalParticles, sizeof(uint));

        uint[] particleIndices = new uint[totalParticles];
        for (int i = 0; i < particleIndices.Length; i++)
            particleIndices[i] = (uint)i;
        _particleIndices.SetData(particleIndices);

        SetupComputeBuffers();
    }

    private void SpawnParticlesIndex()
    {
        Vector3 spawnPoint = spawnCentre;
        List<Particle> _particles = new List<Particle>();

        switch (scenario)
        {
            case SPHScenario.DamBreak:
                for (int x = 0; x < numberToSpawn.x; x++)
                    for (int y = 0; y < numberToSpawn.y; y++)
                        for (int z = 0; z < numberToSpawn.z; z++)
                        {
                            Vector3 spawnPos = spawnPoint + new Vector3(x * particleRadius * 2, y * particleRadius * 2, z * particleRadius * 2);
                            spawnPos += UnityEngine.Random.onUnitSphere * particleRadius * spawnJitter;
                            _particles.Add(CreateParticle(spawnPos));
                        }
                break;

            case SPHScenario.WaterDrop:
                int dropCount = numberToSpawn.x * numberToSpawn.y * numberToSpawn.z;
                for (int i = 0; i < dropCount; i++)
                {
                    Vector3 spawnPos = spawnPoint + UnityEngine.Random.insideUnitSphere * (numberToSpawn.x * particleRadius);
                    _particles.Add(CreateParticle(spawnPos));
                }
                break;

            case SPHScenario.LargePool:
                int poolX = 100;
                int poolY = 50;
                int poolZ = 100;
                for (int x = 0; x < poolX; x++)
                    for (int y = 0; y < poolY; y++)
                        for (int z = 0; z < poolZ; z++)
                        {
                            Vector3 spawnPos = spawnPoint + new Vector3(x * particleRadius * 2, y * particleRadius * 2, z * particleRadius * 2);
                            _particles.Add(CreateParticle(spawnPos));
                        }
                break;

            case SPHScenario.DamBreakWithObstacle:
                for (int x = 0; x < numberToSpawn.x; x++)
                    for (int y = 0; y < numberToSpawn.y; y++)
                        for (int z = 0; z < numberToSpawn.z; z++)
                        {
                            Vector3 spawnPos = spawnPoint + new Vector3(x * particleRadius * 2, y * particleRadius * 2, z * particleRadius * 2);
                            // 留空一块区域作为障碍
                            if (!(x > numberToSpawn.x / 3 && x < numberToSpawn.x / 2 && z > numberToSpawn.z / 3 && z < numberToSpawn.z / 2))
                                _particles.Add(CreateParticle(spawnPos));
                        }
                break;

            case SPHScenario.TaylorGreenVortex:
                int gridSize = 32;
                float spacing = particleRadius * 2;
                for (int x = 0; x < gridSize; x++)
                    for (int y = 0; y < gridSize; y++)
                        for (int z = 0; z < gridSize; z++)
                        {
                            Vector3 pos = spawnPoint + new Vector3(x * spacing, y * spacing, z * spacing);
                            _particles.Add(CreateParticle(pos));
                        }
                break;
        }

        particles = _particles.ToArray();
    }

    private Particle CreateParticle(Vector3 pos)
    {
        return new Particle
        {
            position = pos,
            velocity = Vector3.zero,
            currentForce = Vector3.zero,
            density = 0f,
            pressure = 0f
        };
    }

    private void OnDrawGizmos()
    {
        Gizmos.color = Color.red;
        Gizmos.DrawWireCube(Vector3.zero, boxSize);

        if (Application.isPlaying)
        {
            Gizmos.color = Color.cyan;
            Gizmos.DrawWireSphere(spawnCentre, 0.1f);
        }
    }

    private static readonly int SizeProperty = Shader.PropertyToID("_size");
    private static readonly int ParticlesBufferProperty = Shader.PropertyToID("_particlesBuffer");

    private void Update()
    {
        particleMaterial.SetFloat(SizeProperty, particleRenderSize);
        particleMaterial.SetBuffer(ParticlesBufferProperty, _particlesBuffer);

        if (showParticle)
        {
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

    // SetupComputeBuffers() 以及 FixedUpdate() 与原脚本保持一致

    private void SetupComputeBuffers()
    {
        integrateKernel = shader.FindKernel("Integrate");
        computeForceKernel = shader.FindKernel("ComputeForces");
        densityPressureKernel = shader.FindKernel("ComputeDensityPressure");
        hashParticlesKernel = shader.FindKernel("HashParticles");
        sortKernel = shader.FindKernel("BitonicSort");
        calculateCellOffsetsKernel = shader.FindKernel("CalculateCellOffsets");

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
        shader.SetFloat("radius3", Mathf.Pow(particleRadius, 3));
        shader.SetFloat("radius4", Mathf.Pow(particleRadius, 4));
        shader.SetFloat("radius5", Mathf.Pow(particleRadius, 5));
        shader.SetFloat("radius6", Mathf.Pow(particleRadius, 6));

        shader.SetFloat("rouletteProbability", rouletteProbability);
        //shader.SetInt("enableRussianRoulette", enableRussianRoulette ? 1 : 0);
        //shader.SetInt("minNeighbour", minNeighbour);
        //shader.SetBool("enableNeighborSampling", enableNeighborSampling);
        //shader.SetFloat("neighborInclusionProbability", neighborInclusionProbability);
        shader.SetFloat("_Time", Time.time);
        //shader.SetFloat("alpha", alpha);

        shader.SetBool("applyRRinDensity", ApplyRussianRouletteInDensity);
        shader.SetBool("applyRRinForce", ApplyRussianRouletteInForce);
        shader.SetFloat("samplingPower", samplingPower);


        shader.SetFloat("reservoirSize", reservoirSize);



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

        shader.SetBuffer(computeForceKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(hashParticlesKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(densityPressureKernel, "_cellOffsets", _cellOffsets);
        shader.SetBuffer(calculateCellOffsetsKernel, "_cellOffsets", _cellOffsets);
    }

    private void SortParticles()
    {
        for (var dim = 2; dim <= totalParticles; dim <<= 1)
        {
            shader.SetInt("dim", dim);
            for (var block = dim >> 1; block > 0; block >>= 1)
            {
                shader.SetInt("block", block);
                shader.Dispatch(sortKernel, Mathf.CeilToInt(totalParticles / 256f), 1, 1);
            }
        }
    }

    private void FixedUpdate()
    {
        shader.SetVector("boxSize", boxSize);
        shader.SetFloat("timestep", timestep);
        shader.SetVector("spherePos", collisionSphere.position);
        shader.SetFloat("sphereRadius", collisionSphere.localScale.x / 2);
        shader.SetFloat("_Time", Time.time);

        int groupCount = Mathf.CeilToInt(totalParticles / 256f);

        shader.Dispatch(hashParticlesKernel, groupCount, 1, 1);
        SortParticles();
        shader.Dispatch(calculateCellOffsetsKernel, groupCount, 1, 1);
        shader.Dispatch(densityPressureKernel, groupCount, 1, 1);
        shader.Dispatch(computeForceKernel, groupCount, 1, 1);
        shader.Dispatch(integrateKernel, groupCount, 1, 1);
    }

    private void OnDestroy()
    {
        _argsBuffer?.Release();
        _particlesBuffer?.Release();
        _particleIndices?.Release();
        _particleCellIndices?.Release();
        _cellOffsets?.Release();
    }
}





