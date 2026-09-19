import { useEffect, useRef } from 'react'
import * as THREE from 'three'

function App() {
  const mountRef = useRef(null)

  useEffect(() => {
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0xfafbfc)

    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000)
    camera.position.z = 5

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setSize(window.innerWidth, window.innerHeight)
    mountRef.current.appendChild(renderer.domElement)

    const geometry = new THREE.SphereGeometry(0.5, 32, 32)
    const material = new THREE.MeshStandardMaterial({ color: 0x4a7ba6 })
    const sphere = new THREE.Mesh(geometry, material)
    scene.add(sphere)

    const geometry2 = new THREE.SphereGeometry(0.5, 32, 32)
    const material2 = new THREE.MeshStandardMaterial({ color: 0x4a7ba6 })
    const sphere2 = new THREE.Mesh (geometry2, material2)
    sphere2.position.x = 1.5
    scene.add(sphere2)

    const geometry3 = new THREE.CylinderGeometry(0.05, 0.05, 1.5, 8)
    const material3 = new THREE.MeshStandardMaterial({color: 0x4a7ba6})
    const cylinder = new THREE.Mesh(geometry3, material3)
    const distance = sphere.position.distanceTo(sphere2.position)
    const midpoint = new THREE.Vector3()
    midpoint.addVectors(sphere.position, sphere2.position).multiplyScalar(0.5)
    cylinder.position.copy(midpoint)
    cylinder.lookAt(sphere2.position);
    cylinder.rotateX(Math.PI / 2)
    scene.add(cylinder)

    const light = new THREE.DirectionalLight(0xffffff, 1)
    light.position.set(5, 5, 5)
    scene.add(light)

    const ambientLight = new THREE.AmbientLight(0xffffff, 0.5)
    scene.add(ambientLight)

    function animate() {
      requestAnimationFrame(animate)
      sphere.rotation.y += 0.01
      renderer.render(scene, camera)
    }
    animate()

    return () => {
      if (mountRef.current) {
        mountRef.current.removeChild(renderer.domElement)
      }
    }
  }, [])

  return <div ref={mountRef} />
}

export default App