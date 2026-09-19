import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import cholesterolData from './data/cholesterol.json'

function App() {
  const mountRef = useRef(null)

  useEffect(() => {
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0xfafbfc)

    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000)
    camera.position.z = 15

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setSize(window.innerWidth, window.innerHeight)
    mountRef.current.appendChild(renderer.domElement)

    function createAtom(position, color) {
      const geometry = new THREE.SphereGeometry(0.25, 32, 32)
      const material = new THREE.MeshStandardMaterial({ color: color })
      const sphere = new THREE.Mesh(geometry, material)
      sphere.position.set(position[0], position[1], position[2])
      return sphere
    }

    for (const atom of cholesterolData.atoms) {
      const atom_position = createAtom(atom.position, 0x4a7ba6)
      scene.add(atom_position)
    }
    
    function createBond(pos1, pos2) {
      const v1 = new THREE.Vector3(pos1[0], pos1[1], pos1[2])
      const v2 = new THREE.Vector3(pos2[0], pos2[1], pos2[2])
      const distance = v1.distanceTo(v2)
      const midpoint = new THREE.Vector3()
      midpoint.addVectors(v1, v2).multiplyScalar(0.5)
      
      const geometry2 = new THREE.CylinderGeometry(0.05, 0.05, distance, 10)
      const material2 = new THREE.MeshStandardMaterial({color: 0x4a7ba6})
      const bond = new THREE.Mesh(geometry2, material2)
      bond.position.copy(midpoint)
      bond.lookAt(v2)
      bond.rotateX(Math.PI /2 )
      return bond
    }

    for (const bond of cholesterolData.bonds) {
      const bond_orientation = createBond(cholesterolData.atoms[bond[0]].position, cholesterolData.atoms[bond[1]].position)
      scene.add(bond_orientation)
    }
    const light = new THREE.DirectionalLight(0xffffff, 1)
    light.position.set(5, 5, 5)
    scene.add(light)

    const ambientLight = new THREE.AmbientLight(0xffffff, 0.5)
    scene.add(ambientLight)

    function animate() {
      requestAnimationFrame(animate)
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