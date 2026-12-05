// Coordinates in this module are CSS pixels. Canvas backing pixels are applied separately.
export function previewGeometry(frameWidth,frameHeight,containerWidth,containerHeight,{fit='contain',mirror=false}={}) {
  if([frameWidth,frameHeight,containerWidth,containerHeight].some(value=>!Number.isFinite(value)||value<=0))
    throw new Error('Preview and frame dimensions must be positive.');
  if(!['contain','cover'].includes(fit))throw new Error('Unsupported preview fit.');
  const scale=(fit==='cover'?Math.max:Math.min)(containerWidth/frameWidth,containerHeight/frameHeight);
  const displayWidth=frameWidth*scale,displayHeight=frameHeight*scale;
  return {frameWidth,frameHeight,containerWidth,containerHeight,fit,mirror,scale,
    displayWidth,displayHeight,offsetX:(containerWidth-displayWidth)/2,offsetY:(containerHeight-displayHeight)/2};
}

export function mapBox(bbox,geometry) {
  const [x1,y1,x2,y2]=bbox;
  const left=geometry.mirror?geometry.frameWidth-x2:x1;
  const right=geometry.mirror?geometry.frameWidth-x1:x2;
  return [geometry.offsetX+left*geometry.scale,geometry.offsetY+y1*geometry.scale,
    geometry.offsetX+right*geometry.scale,geometry.offsetY+y2*geometry.scale];
}

export function canvasBackingSize(cssWidth,cssHeight,devicePixelRatio=1) {
  const ratio=Math.max(1,Number.isFinite(devicePixelRatio)?devicePixelRatio:1);
  return {width:Math.max(1,Math.round(cssWidth*ratio)),height:Math.max(1,Math.round(cssHeight*ratio)),ratio};
}
