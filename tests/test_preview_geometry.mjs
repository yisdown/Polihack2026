import test from 'node:test';
import assert from 'node:assert/strict';
import {previewGeometry,mapBox,canvasBackingSize} from '../app/static/js/preview_geometry.js';

const near=(actual,expected)=>assert.ok(Math.abs(actual-expected)<.001,`${actual} != ${expected}`);

test('landscape and portrait images fit matching containers without offsets',()=>{
  for(const [width,height] of [[640,360],[360,640]]){
    const g=previewGeometry(width,height,width/2,height/2);
    near(g.scale,.5);near(g.offsetX,0);near(g.offsetY,0);
    assert.deepEqual(mapBox([0,0,width,height],g),[0,0,width/2,height/2]);
  }
});

test('contain accounts for letterboxing in both mismatched orientations',()=>{
  const landscape=previewGeometry(640,360,360,640);
  near(landscape.scale,360/640);near(landscape.offsetY,218.75);
  assert.deepEqual(mapBox([0,0,640,360],landscape),[0,218.75,360,421.25]);
  const portrait=previewGeometry(360,640,640,360);
  near(portrait.scale,360/640);near(portrait.offsetX,218.75);
  assert.deepEqual(mapBox([0,0,360,640],portrait),[218.75,0,421.25,360]);
});

test('cover accounts for cropping, resize and orientation change',()=>{
  const crop=previewGeometry(640,360,360,640,{fit:'cover'});
  near(crop.scale,640/360);assert.ok(crop.offsetX<0);
  near(mapBox([220,120,420,240],crop)[0],(220*crop.scale)+crop.offsetX);
  const resized=previewGeometry(640,360,720,360);
  near(resized.offsetX,40);
  const rotated=previewGeometry(360,640,360,640);
  near(rotated.offsetX,0);
});

test('square inference size does not enter display mapping; left center right stay ordered',()=>{
  const geometry=previewGeometry(640,360,360,640);
  const boxes=[[20,100,60,140],[300,100,340,140],[580,100,620,140]];
  const centers=boxes.map(box=>{const mapped=mapBox(box,geometry);return (mapped[0]+mapped[2])/2;});
  assert.ok(centers[0]<centers[1]&&centers[1]<centers[2]);
  assert.equal(canvasBackingSize(360,640,3).width,1080);
  assert.equal(canvasBackingSize(360,640,3).height,1920);
  near(centers[1],180);
});

test('mirror mode maps front-camera boxes without altering source coordinates',()=>{
  const normal=previewGeometry(640,360,640,360);
  const mirrored=previewGeometry(640,360,640,360,{mirror:true});
  assert.deepEqual(mapBox([20,100,60,140],normal),[20,100,60,140]);
  assert.deepEqual(mapBox([20,100,60,140],mirrored),[580,100,620,140]);
});
